#!/usr/bin/env python3
# Validate and reidentify a privately staged recovery candidate before publication.
"""Only accept a checked logical source, never an arbitrary replacement pathname."""

from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.publication_records import Transformation
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.restoration import stage_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, inspect_state

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_seal import Evidence, Pins
    from compute_ops.core.state.publication_stage import Stage
    from compute_ops.core.state.recovery import RestoreReceipt
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class CopyInput:
    """Borrow one validated source snapshot for the duration of private staging."""

    source: sqlite3.Connection
    expected: Stamp
    proof: VerifiedAccount
    receipt: RestoreReceipt
    pins: Pins

    def validate(self) -> None:
        """Reject stale, unbound or unpinned sources before copying."""
        if (
            not self.source.in_transaction
            or inspect_state(self.source) != self.expected
        ):
            message = "Expected an unchanged source snapshot for staging"
            raise StateError(message)
        if self.proof.provider != "vast":
            message = "Expected verified Vast ownership for the incoming installation"
            raise StateError(message)
        verify_account(self.source, self.proof)


def prepare_copy(job: Publication, stage: Stage, incoming: CopyInput) -> Evidence:
    """Copy the snapshot and derive expectations independently from the input."""
    incoming.validate()
    owner = job.guard.require_exclusive()
    with ExitStack() as stack:
        pin(stack, job, stage.name).require_inode(stage.inode)
    with guarded_installation(job.guard, owner, stage=stage) as grant:
        with connection(grant.path, grant, create=True) as db:
            incoming.source.backup(db)
        with connection(grant.path, grant) as db:
            result = stage_recovery(db, incoming.expected, incoming.receipt)
    transform = Transformation(result.current, incoming.receipt)
    return transform.expected(incoming.source, incoming.pins)
