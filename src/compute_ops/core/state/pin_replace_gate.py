#!/usr/bin/env python3
# Commit one step of a key replacement through the gate the installation needs.
"""A step is audited as a pin repair while a restoration recovery is pending."""

from collections.abc import Callable
from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.pin_replace import settle_replacement
from compute_ops.core.state.pin_sync import read_synced_pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin, PinFile
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount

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
