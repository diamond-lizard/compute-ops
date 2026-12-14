#!/usr/bin/env python3
# Capture mutually consistent account, operation, recovery and pin evidence.
"""Read SQLite first, then fingerprint requested files outside the transaction."""

import sqlite3
from dataclasses import dataclass

from vast_engine.state.database import snapshot
from vast_engine.state.installation import Installation
from vast_engine.state.observation_rows import current, require_same, transferred
from vast_engine.state.operation_observations import Outcome, Work
from vast_engine.state.pin_evidence import PendingPin
from vast_engine.state.pins import HostKey, host_key, pending_pin
from vast_engine.state.recovery import Recovery, pending_recovery
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, stamp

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


def _moves(
    db: sqlite3.Connection, previous: Frame | None, work: tuple[Work, ...]
) -> tuple[Outcome, ...]:
    """Follow a disappearing identity by primary key only, never by label."""
    if previous is None:
        return ()
    remaining = {item.outcome.op_id: item.outcome for item in work}
    moved = list(previous.archived)
    for item in previous.work:
        old = item.outcome
        latest = remaining.get(old.op_id)
        if latest is None:
            moved.append(transferred(db, old))
        else:
            require_same(old, latest)
    return tuple(moved)


def capture(
    tree: Installation,
    slots: tuple[int, ...],
    previous: Frame | None,
) -> Frame:
    """Close SQL before any file inspection and retain no borrowed objects."""
    with snapshot(tree.path) as db:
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
        archived = _moves(db, previous, work)
        records = tuple(
            PinRecord(slot, pending_pin(db, slot), host_key(db, slot)) for slot in slots
        )
    pins = tuple((slot, tree.pin(slot)) for slot in slots)
    return Frame(observed, bindings, recovery, work, archived, records, pins)


def recheck(tree: Installation, slots: tuple[int, ...], frame: Frame) -> None:
    """Bound retries even if a writer keeps committing between probes."""
    if capture(tree, slots, frame) != frame:
        message = "Local state kept changing; refresh incomplete observations"
        raise StateError(message)
