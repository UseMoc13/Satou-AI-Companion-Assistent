"""C16-G7: cooperative, cross-process desktop-input lock (stdlib only).

Windows processes using this module compete for ONE byte-range lock in the
same user's TEMP folder. POSIX uses flock for mock/CI parity. This does NOT
intercept external applications which do not adopt the protocol; it is not a
Windows-wide mouse policy, driver lock, or an authorization grant.

The file holds one zero byte, no coordinates, credentials or process IDs.
It is NEVER unlinked: deleting a locked path would allow a new inode and
break mutual exclusion. A terminated process releases the OS lock.
"""
from __future__ import annotations

import os
import stat
import tempfile
from pathlib import Path

_LOCK_NAME = "satou-c16-desktop-input-v1.lock"


class InputLockDenied(RuntimeError):
    """Sanitized reason only; do not include private paths or OS errors."""


class DesktopInputLock:
    """Non-blocking, fail-closed cooperative lock; one owner per instance."""

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(tempfile.gettempdir()) / _LOCK_NAME if path is None else Path(path)
        self._fd: int | None = None

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> bool:
        if self._fd is not None:
            # No recursive acquisition or accidental second lock.
            return False
        fd = None
        try:
            flags = os.O_RDWR | os.O_CREAT
            if hasattr(os, "O_CLOEXEC"):
                flags |= os.O_CLOEXEC
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            fd = os.open(self._path, flags, 0o600)
            meta = os.fstat(fd)
            if not stat.S_ISREG(meta.st_mode):
                raise OSError("unsafe_lock_target")
            if os.name != "nt" and meta.st_uid != os.getuid():
                raise OSError("unsafe_lock_owner")
            if os.name == "nt":
                import msvcrt
                # A fixed byte region is required by msvcrt.locking.
                if meta.st_size == 0:
                    os.write(fd, b"\0")
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._fd = fd
            return True
        except (OSError, ValueError, OverflowError):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            return False

    def release(self) -> None:
        fd, self._fd = self._fd, None
        if fd is None:
            return
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def __enter__(self) -> "DesktopInputLock":
        if not self.acquire():
            raise InputLockDenied("desktop_input_busy_or_unavailable")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


def run_with_input_lock(action, *, lock_factory=DesktopInputLock):
    """Invoke a synchronous trusted action once, or deny without invoking it.

    This helper does not approve user consent or grant a PC/GESTURE lease;
    those independent checks remain required by the caller. Never retries.
    """
    lock = lock_factory()
    with lock:
        return action()
