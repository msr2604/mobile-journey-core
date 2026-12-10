"""The book on disk: one snapshot file plus an append-only event log.

`book.json` is rewritten atomically after every change, so a reader (the dashboard, the next
agent, a person) never sees a half-written file, and a crash loses nothing that was applied.
`events.jsonl` keeps every change in order for the live feed and for audit.

One writer at a time: a store holds an exclusive lock on the app's folder while it is open,
because two processes each rewriting the snapshot from their own memory would silently drop
each other's changes. Readers (a dashboard, a status command) need no lock. The lock is
`fcntl` on macOS and Linux and `msvcrt` on Windows; reading needs neither.
"""

import importlib
import json
from pathlib import Path
from types import TracebackType
from typing import IO, Any, Self

from journey_core.book.book import Book, Clock, utc_now
from journey_core.book.model import Event
from journey_core.errors import ConfigError
from journey_core.files import write_atomic, write_json
from journey_core.workspace import AppSpace


def _lock(handle: IO[str]) -> None:
    """An exclusive lock on `handle` that does not wait. Raises OSError when it is held."""
    try:
        fcntl = importlib.import_module("fcntl")
    except ImportError:         # Windows
        msvcrt = importlib.import_module("msvcrt")
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle: IO[str]) -> None:
    try:
        fcntl = importlib.import_module("fcntl")
    except ImportError:
        msvcrt = importlib.import_module("msvcrt")
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return
    fcntl.flock(handle, fcntl.LOCK_UN)


class BookStore:
    def __init__(self, space: AppSpace, clock: Clock = utc_now) -> None:
        self._space = space
        self._clock = clock
        self._lock: IO[str] | None = None

    def open(self, app_id: str, platform: str) -> Book:
        """The saved book (or a new empty one), wired so every change is saved at once.
        Raises ConfigError when another process already has this app open."""
        self._take_lock()
        if not self._space.book.exists():
            return Book(app_id, platform, clock=self._clock, sink=self._persist)
        try:
            book = Book.from_dict(_parsed(self._space.book), clock=self._clock,
                                  sink=self._persist)
            if (book.app_id, book.platform) != (app_id, platform):
                raise ConfigError(
                    f"{self._space.book} is for {book.app_id} on {book.platform}, not "
                    f"{app_id} on {platform}: it was moved or copied here")
        except BaseException:
            self.close()
            raise
        return book

    def close(self) -> None:
        if self._lock is not None:
            _unlock(self._lock)
            self._lock.close()
            self._lock = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, kind: type[BaseException] | None, err: BaseException | None,
                 trace: TracebackType | None) -> None:
        self.close()

    def _take_lock(self) -> None:
        if self._lock is not None:
            return
        self._space.root.mkdir(parents=True, exist_ok=True)
        handle = (self._space.root / ".lock").open("w", encoding="utf-8")
        try:
            _lock(handle)
        except OSError:
            handle.close()
            raise ConfigError(
                "another journey process is already working on this app; wait for it to "
                "end, or stop it") from None
        self._lock = handle

    def _persist(self, book: Book, event: Event) -> None:
        """Save the list, then log the event. If the log cannot be written, the list on disk
        is put back as it was, as the book puts back its memory: the two never disagree."""
        path = self._space.book
        before = path.read_text(encoding="utf-8") if path.exists() else None
        write_json(path, book.to_dict())
        try:
            self._space.events.parent.mkdir(parents=True, exist_ok=True)
            with self._space.events.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
        except BaseException:
            if before is None:
                path.unlink(missing_ok=True)
            else:
                write_atomic(path, before)
            raise


def read_book(space: AppSpace) -> dict[str, Any] | None:
    """The saved snapshot as plain data, for read-only views."""
    if not space.book.exists():
        return None
    return _parsed(space.book)


def _parsed(path: Path) -> dict[str, Any]:
    """A saved journey list. One that is not JSON (edited by hand) is said plainly, not
    shown as a traceback."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        raise ConfigError(f"{path} is not valid JSON ({err}): fix it, or move it away to "
                          "start a new list") from err
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must hold one JSON object")
    return data


def read_events(space: AppSpace, limit: int = 50) -> list[dict[str, Any]]:
    """The newest `limit` events, oldest first; every event when `limit` is 0 or less."""
    if not space.events.exists():
        return []
    lines = (_last_lines(space.events, limit) if limit > 0
             else space.events.read_text(encoding="utf-8").split("\n"))
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue                     # a line being written right now
    return out


def _last_lines(path: Path, limit: int, chunk: int = 64 * 1024) -> list[str]:
    """The last `limit` lines of a file, read from its end: a long log is not read whole
    to show its newest events."""
    with path.open("rb") as f:
        f.seek(0, 2)
        end = f.tell()
        data = b""
        while end > 0 and data.count(b"\n") <= limit:
            start = max(0, end - chunk)
            f.seek(start)
            data = f.read(end - start) + data
            end = start
    # split on "\n" only: other line-ending characters can be inside an event's text
    lines = [x for x in data.decode("utf-8", errors="replace").split("\n") if x.strip()]
    return lines[-limit:] if end == 0 else lines[1:][-limit:]   # the first may be cut
