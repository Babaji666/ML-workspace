"""Keep one CLI server owner for a canonical local workspace directory."""

import errno
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ml_workspace.errors import Conflict


@contextmanager
def serve_lock(root: Path, *, name: str = ".serve.lock") -> Iterator[None]:
    # Keep the file in place. Closing the handle releases the OS lock even on process exit.
    with (root / name).open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK}:
                raise
            raise Conflict("This workspace already has a running server. Stop it first.") from error
        yield
