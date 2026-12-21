#!/usr/bin/env python3
# Independently verify a restore stage, including its mandatory recovery gate.
"""Compare with evidence derived from the backup, never from the stage itself."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.publication_files import require_no_executions
from compute_ops.core.state.publication_records import observed
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.restore_stage_copy import staged_pins
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.publication_context import Destination
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_seal import Evidence
    from compute_ops.core.state.publication_stage import Stage
    from compute_ops.core.state.recovery import Recovery


def require_fresh(destination: Destination, evidence: Evidence) -> None:
    """Refuse an identity equal to the outgoing active tree or its prior witness."""
    outgoing = destination.outgoing
    old = {outgoing} if outgoing is not None else set()
    if destination.previous is not None:
        old.add(destination.previous.current)
    if evidence.stamp.installation_id in old:
        message = "Staged installation identity matches the outgoing installation"
        raise StateError(message)


def _contents(job: Publication, stage: Stage) -> None:
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        tree.files()
        require_no_executions(tree)


def verify_staged(job: Publication, stage: Stage, evidence: Evidence) -> Recovery:
    """Reopen the stage and require the recovery gate, whatever the destination.

    The gate is required even when no installation is being replaced. The pin
    files actually in the stage must be exactly the intended set, and the
    records are compared with the expected evidence.
    """
    owner = job.guard.require_exclusive()
    pins = staged_pins(job, stage)
    if pins != evidence.pins:
        message = "Staged known-hosts differ from the preserved pin set"
        raise SnapshotMismatchError(message)
    _contents(job, stage)
    with (
        guarded_installation(job.guard, owner, stage=stage) as grant,
        snapshot(grant) as db,
    ):
        gate = pending_recovery(db)
        facts = observed(db, pins)
    if gate is None:
        message = "Staged restore does not require recovery; kept for inspection"
        raise StateError(message)
    if facts != evidence or gate.current != evidence.stamp:
        message = "Staged restore differs from its expected evidence"
        raise SnapshotMismatchError(message)
    return gate
