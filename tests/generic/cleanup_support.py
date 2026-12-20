#!/usr/bin/env python3
# Build isolated rental recovery scenarios with make pytest.
"""Reuse the deletion ledger while opening a new connection at every boundary."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, VOLUME, identified, prepared
from deletion_support import DISK, Ledger, empty_ledger
from state_support import ACCOUNT, new_id, observed

from compute_ops.core.state.attempts import Attempt, mark_unclear, read_attempt
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import NegativeLookup, TargetCheck
from compute_ops.core.state.dispatch import record_dispatch, start_rental
from compute_ops.core.state.operation_ids import OperationIds

if TYPE_CHECKING:
    from pathlib import Path

    from startup_support import Startup

    from compute_ops.core.state.deletions import Deletion


def interrupted(run: Startup) -> tuple[Ledger, str]:
    """Recover from previously persisted readiness without rerunning any probes."""
    ledger = Ledger(run.path, run.owner)
    with snapshot(run.path) as db:
        op_id = read_attempt(db, run.attempt_id).op_id
    with ledger.write() as db:
        recover_rental(db, ACCOUNT, op_id, 8)
    return ledger, op_id


def cleanup(ledger: Ledger, op_id: str, check: TargetCheck) -> Deletion:
    """Create or resume the next authorization under the bound account."""
    with ledger.write() as db:
        return authorize_cleanup(db, ACCOUNT, op_id, check, 10)


def fresh_disk(directory: Path) -> tuple[Ledger, Attempt]:
    """Stop after confirming fresh storage and before requesting compute."""
    ledger = empty_ledger(directory)
    with ledger.write() as db:
        volume = start_rental(new_id(db), ACCOUNT, FRESH, prepared(VOLUME), 1)
    result = identified(volume, DISK.identity.native_id, 2)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, result)
    return ledger, volume


def possible_instance(directory: Path) -> tuple[Ledger, Attempt]:
    """Leave the instance uncertain at the start of ordered cleanup."""
    ledger, volume = fresh_disk(directory)
    request = prepared(INSTANCE)
    with ledger.write() as db:
        attempt = record_dispatch(OperationIds(db, volume.op_id), ACCOUNT, request, 3)
    with ledger.write() as db:
        mark_unclear(db, ACCOUNT, attempt.attempt_id, 4)
    with ledger.write() as db:
        recover_rental(db, ACCOUNT, attempt.op_id, 5)
    return ledger, attempt


def rechecked(ledger: Ledger, attempt: Attempt) -> TargetCheck:
    """Supply an exact negative match for this one observed revision."""
    evidence = NegativeLookup(attempt.attempt_id, attempt.label, observed(ledger.path))
    return replace(DISK, negative=evidence)


def exhausted_disk(ledger: Ledger, sent: Attempt) -> Deletion:
    """Exhaust volume cleanup while the instance still has no verified match."""
    disk = cleanup(ledger, sent.op_id, rechecked(ledger, sent))
    for _ in range(disk.remaining):
        debit = ledger.charge(disk, rechecked(ledger, sent))
        ledger.reply(debit, Reply.IN_USE)
        disk = ledger.read(disk)
    return disk
