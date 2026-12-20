#!/usr/bin/env python3
# Record or fail the syncs of the first slot file and its directory in a test.
"""A real fsync injected through the writer, never a patched module attribute."""

import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY
from pin_support import slot_file
from rental_fixtures import Execution, offer
from state_fixtures import decided

from compute_ops.core.state.attempts import Attempt
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import RentalStart, begin

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from state_fixtures import Bound


class SlotSync:
    """Sync for real; note each slot file or directory sync and what was committed."""

    def __init__(self, root: Path, fail: tuple[str, int] | None = None) -> None:
        """Fail the nth sync (1-based) of "file" or "dir" when ``fail`` is set."""
        self.root, self.fail = root, fail
        self.events: list[tuple[str, bool]] = []

    def __call__(self, fd: int) -> None:
        """Sync one descriptor, recording slot entries and whether a key is saved."""
        kind = self.kind(os.fstat(fd))
        if kind:
            self.events.append((kind, self.saved()))
            self.maybe_fail(kind)
        os.fsync(fd)

    def maybe_fail(self, kind: str) -> None:
        """Raise on the chosen occurrence of a slot file or directory sync."""
        nth = sum(name == kind for name, _ in self.events)
        if self.fail == (kind, nth):
            raise OSError(5, "injected sync failure")

    def saved(self) -> bool:
        """Report whether any host key is committed, through a read-only handle."""
        path = self.root / "active" / "state.sqlite3"
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
            return bool(db.execute("SELECT count(*) FROM host_key").fetchone()[0])

    def kind(self, info: os.stat_result) -> str:
        """Name the slot file or its directory, and nothing else."""
        slot = slot_file(self.root)
        directory = stat.S_ISDIR(info.st_mode)
        try:
            same = os.path.samestat(info, (slot.parent if directory else slot).stat())
        except FileNotFoundError:
            return ""
        if not same:
            return ""
        return "dir" if directory else "file"


@contextmanager
def running_synced(bound: Bound, sync: SlotSync) -> Iterator[Execution]:
    """Begin a rental under a writer that syncs through ``sync``."""
    with writer(bound.root, sync_directory=sync) as held:
        choice = decided(held, bound.account, 1)
        started = begin(held, choice, RentalStart(POLICY, offer(bound.root, INSTANCE)))
        assert isinstance(started, Attempt)
        yield Execution(held, bound, started, 1)
