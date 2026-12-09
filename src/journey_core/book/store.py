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
import os
import tempfile
from pathlib import Path
from types import TracebackType
from typing import IO, Any, Self

from journey_core.book.book import Book, Clock, utc_now
from journey_core.book.model import Event
from journey_core.errors import ConfigError
from journey_core.workspace import AppSpace


def write_atomic(path: Path, text: str) -> None:
    """Write next to the target, then rename over it: readers see the old or the new file.
    The file is flushed to disk before the rename, and the folder after it, so a power cut
    leaves one of the two whole. It gets the usual permissions (0644 under the usual
    umask), not the private 0600 a temporary file starts with, so a dashboard running as
    another user can read it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o666 & ~_umask())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    _sync_folder(path.parent)


def _umask() -> int:
    mask = os.umask(0)          # the only way to read it is to set it, so set it back
    os.umask(mask)
    return mask


def _sync_folder(folder: Path) -> None:
    """Make the rename itself survive a power cut. Not possible everywhere (Windows)."""
    try:
        fd = os.open(folder, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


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


def write_json(path: Path, data: Any) -> None:
    write_atomic(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")


class BookStore:
    def __init__(self, space: AppSpace, clock: Clock = utc_now) -> None:
        self._space = space
        self._clock = clock
        self._lock: IO[str] | None = None

    def open(self, app_id: str, platform: str) -> Book:
        """The saved book (or a new empty one), wired so every change is saved at once.
        Raises ConfigError when another process already has this app open."""
        self._take_lock()
        if self._space.book.exists():
            return Book.from_dict(_parsed(self._space.book), clock=self._clock,
                                  sink=self._persist)
        return Book(app_id, platform, clock=self._clock, sink=self._persist)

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
        write_json(self._space.book, book.to_dict())
        self._space.events.parent.mkdir(parents=True, exist_ok=True)
        with self._space.events.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")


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
    """The newest `limit` events, oldest first."""
    if not space.events.exists():
        return []
    lines = space.events.read_text(encoding="utf-8").splitlines()[-limit:]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue                     # a line being written right now
    return out
