#!/usr/bin/env python3
# Capture mutually consistent account, operation, recovery and pin evidence.
"""Read SQLite first, then fingerprint requested files outside the transaction."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.local_inventory import stored
from compute_ops.core.state.observation_rows import current, transfers
from compute_ops.core.state.operation_observations import ObservedOperation, Work
from compute_ops.core.state.pins import HostKey, host_key, pending_pin
from compute_ops.core.state.recovery import Recovery, pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.local_inventory import Inventory
    from compute_ops.core.state.operation_outcome import Outcome
    from compute_ops.core.state.operation_probe import LockProbe
    from compute_ops.core.state.pin_evidence import PendingPin

type Bindings = tuple[tuple[str, str], ...]
type Digests = tuple[tuple[int, bytes | None], ...]


def accounts(db: sqlite3.Connection) -> Bindings:
    """Return stable, ordered account identities for all bound providers."""
    rows = db.execute("SELECT provider, account_id FROM binding ORDER BY provider")
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class PinRecord:
    """Never mistake a pending file change for settled trust."""

    slot: int
    pending: PendingPin | None
    recorded: HostKey | None


@dataclass(frozen=True, slots=True)
class Frame:
    """One guarded observation of live rows and any just-completed transfers."""

    observed: Stamp
    bindings: Bindings
    recovery: Recovery | None
    work: tuple[Work, ...]
    archived: tuple[Outcome, ...]
    records: tuple[PinRecord, ...]
    pins: Digests
    inventory: Inventory

    def inspect(
        self, tree: Installation, probe: LockProbe
    ) -> tuple[ObservedOperation, ...]:
        """Probe this frame's operations with the reader's own dependency."""
        origin = self.observed.installation_id
        return tuple(
            ObservedOperation.inspect(tree, item, origin, probe) for item in self.work
        )


def capture(
    tree: Installation,
    slots: tuple[int, ...],
    previous: Frame | None,
) -> Frame:
    """Close SQL before any file inspection and retain no borrowed objects."""
    with snapshot(tree) as db:
        observed = stamp(db)
        if (
            previous is not None
            and previous.observed.installation_id != observed.installation_id
        ):
            message = "Installation changed during guarded read; inspect local state"
            raise StateError(message)
        bindings = accounts(db)
        recovery = pending_recovery(db)
        work = current(db)
        archived = (
            previous.archived + transfers(db, previous.work, work)
            if previous is not None
            else ()
        )
        records = tuple(
            PinRecord(slot, pending_pin(db, slot), host_key(db, slot)) for slot in slots
        )
        rows = stored(db)
    pins = tuple((slot, tree.pin(slot)) for slot in slots)
    inventory = rows.listed(tree)
    return Frame(observed, bindings, recovery, work, archived, records, pins, inventory)
