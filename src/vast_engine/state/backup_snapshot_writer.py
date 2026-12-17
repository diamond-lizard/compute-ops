#!/usr/bin/env python3
# Grant the staged snapshot file write authority from the caller's writer lock.
"""Borrow the caller's writer lock and slot; never own or release either."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.locks import WriterLock
    from vast_engine.state.write_slot import WriteSlot


@dataclass(frozen=True, slots=True, eq=False)
class SnapshotWriter:
    """Structurally a connection writer for exactly one staged database path."""

    lock: WriterLock
    path: Path

    def require_writer(self, path: Path) -> WriteSlot:
        """Verify live ownership and the exact path, then lend the write slot."""
        if path != self.path:
            message = "Writer grant covers only the staged backup snapshot"
            raise StateError(message)
        self.lock.require_root(self.lock.root)
        return self.lock.write_slot
