#!/usr/bin/env python3
# Commit one step of a key replacement through the gate the installation needs.
"""A step is audited as a pin repair while a restoration recovery is pending."""

from collections.abc import Callable
from contextlib import contextmanager
from typing import TYPE_CHECKING

from vast_engine.identity import ResourceKind
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.operation_write import Decision, write
from vast_engine.state.pin_replace import settle_replacement
from vast_engine.state.pin_sync import read_synced_pin
from vast_engine.state.recovery import pending_recovery
from vast_engine.state.recovery_progress import Action, Resolution
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from vast_engine.identity import ResourceId
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.pin_evidence import PendingPin, PinFile
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.transactions import Stamp

type Clock = Callable[[], int]


def current_stamp(owner: WriterLock) -> Stamp:
    """Read the installation and revision as the live writer sees them."""
    with installation(owner.root, owner) as tree, snapshot(tree) as db:
        return stamp(db)


@contextmanager
def committing(
    owner: WriterLock, instance: ResourceId, decision: Decision
) -> Iterator[sqlite3.Connection]:
    """Open one short write; during a recovery it is audited as a pin repair."""
    with installation(owner.root, owner) as tree:
        with snapshot(tree) as db:
            recovering = pending_recovery(db) is not None
        audit = None
        if recovering:
            audit = Resolution(
                action=Action.PIN,
                kind=ResourceKind.INSTANCE,
                native_id=instance.native_id,
                at=decision.at,
            )
        with write(tree, decision, audit) as db:
            yield db


def settle_new(
    owner: WriterLock,
    proof: VerifiedAccount,
    pending: PendingPin,
    reader: Reader,
    clock: Clock,
) -> PinFile:
    """Sync the swapped file, read it back and record its key as the trusted one."""
    target = pending.request.target
    seen = read_synced_pin(owner, target, reader)
    at = clock()
    decision = Decision(current_stamp(owner), proof, at)
    with committing(owner, target.instance, decision) as db:
        settle_replacement(db, proof, pending, seen, at)
    return seen
