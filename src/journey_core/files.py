"""Files written whole: a reader sees the old file or the new one, never half of one."""

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any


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


_UMASK_LOCK = threading.Lock()
_UMASK: dict[str, int] = {}             # "mask": the umask, once read


def _umask() -> int:
    """The process's umask. The only way to read it is to set it and set it back, and a
    file another thread makes in between would get 0666: so it is read once, under a lock,
    and kept (journey never changes it)."""
    with _UMASK_LOCK:
        if "mask" not in _UMASK:
            mask = os.umask(0o077)       # in the moment it is set, the safest mask
            os.umask(mask)
            _UMASK["mask"] = mask
        return _UMASK["mask"]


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


def write_json(path: Path, data: Any) -> None:
    write_atomic(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
