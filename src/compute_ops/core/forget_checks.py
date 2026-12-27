#!/usr/bin/env python3
# Imported by forgetting: the refusals it makes before and after its question.
"""Contradicting records and an instance not proven absent both refuse."""

from typing import TYPE_CHECKING

from compute_ops.core.forget_advice import advice, forced
from compute_ops.core.forget_report import contradiction
from compute_ops.core.forgetting import (
    ForgetUnknownError,
    RecordsContradictError,
    StillOnAccountError,
)
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.installation import installation
from compute_ops.core.state.instance_readable import forcible
from compute_ops.core.state.instance_selection import select_records
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.deletion_port import Observer, Target
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


def require_consistent(
    root: Path, proof: VerifiedAccount, instance: ResourceId, command: str
) -> None:
    """Refuse records of an instance which disagree or are mixed with another's."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        records = select_records(db, instance)
        if not records.contradictory:
            return
        message = contradiction(records)
        if forcible(db, records):
            message += (
                f". Then {forced(command, instance)} discards this instance's "
                "records; that proves nothing about the instance"
            )
    raise RecordsContradictError(message)


def require_absent(
    observer: Observer,
    access: StateAccess,
    proof: VerifiedAccount,
    target: Target,
) -> None:
    """Refuse unless a complete listing of this kind shows the target absent.

    For an instance with a record the refusal says what to do next.
    """
    presence = observer.observe(target, inventory=True)
    if presence is Presence.ABSENT:
        return
    next_steps = None
    if target.kind is ResourceKind.INSTANCE:
        next_steps = advice(
            access.root,
            proof,
            target.identity,
            access.tool.command_name,
            listed=presence is Presence.LIVE,
        )
    if presence is Presence.LIVE:
        raise StillOnAccountError(target.kind.value, target.qualified, next_steps)
    raise ForgetUnknownError(target, next_steps)
