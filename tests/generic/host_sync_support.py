#!/usr/bin/env python3
# Observe, or fail, the directory and file syncs of one known-hosts directory.
"""Real syncs, injected through the writer; the installation guard is probed too."""

import fcntl
import os
import stat
from pathlib import Path

from pin_support import slot_file

from compute_ops.core.state.layout_entries import GUARD


class HostSync:
    """Sync for real; record syncs of the known-hosts directory and its files.

    ``exclusive`` says, per recorded sync, whether the installation guard was
    held exclusively at that moment.
    """

    def __init__(self, root: Path, fail_at: int | None = None) -> None:
        """Fail the nth recorded sync (1-based) when ``fail_at`` is set."""
        self.hosts = slot_file(root).parent.resolve()
        self.guard = root / GUARD
        self.fail_at = fail_at
        self.events: list[str] = []
        self.exclusive: list[bool] = []

    def kind(self, fd: int) -> str:
        """Name a sync of the pin directory or of a file inside it."""
        info = os.fstat(fd)
        if stat.S_ISDIR(info.st_mode):
            return "dir" if os.path.samestat(info, self.hosts.stat()) else ""
        parent = Path(f"/proc/self/fd/{fd}").readlink().parent
        return "file" if parent == self.hosts else ""

    def exclusive_held(self) -> bool:
        """Whether another handle would find the installation guard held exclusively."""
        fd = os.open(self.guard, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        finally:
            os.close(fd)
        return False

    def __call__(self, fd: int) -> None:
        """Record the sync, failing the chosen occurrence, else sync for real."""
        kind = self.kind(fd)
        if not kind:
            os.fsync(fd)
            return
        self.events.append(kind)
        self.exclusive.append(self.exclusive_held())
        if self.fail_at == len(self.events):
            raise OSError(5, "injected sync failure")
        os.fsync(fd)
