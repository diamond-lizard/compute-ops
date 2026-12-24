#!/usr/bin/env python3
# Record manual resources and settle recorded ones through public effects.
"""Adoption, confirmed deletion and forgetting each run under their own writer."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

from attempt_support import POLICY
from state_fixtures import committed, decided

from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget, Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Absence, Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operations import begin
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.resources import Observation, Resource, Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from state_fixtures import Bound


def adopted(bound: Bound, native_id: str, kind: ResourceKind, at: int = 5) -> Resource:
    """Adopt a live resource manually; it carries no accepted terms."""
    identity = ResourceId(bound.account.provider, native_id)
    label = f"{POLICY.prefix}_{uuid4().hex}"
    with writer(bound.root) as owner:
        pins = inspect_pins(bound.root / "active")
        seen = Observation(Target(identity, kind, label), at, pins)
        with committed(owner, bound.account) as db:
            return adopt_manual(db, bound.account, seen, POLICY.prefix)


def live(item: Resource) -> TargetCheck:
    """Describe a fresh provider listing that still shows the resource."""
    return TargetCheck(item.target.identity, item.target.kind, Presence.LIVE)


def destroyed(bound: Bound, target: TargetCheck, at: int = 10) -> Deletion:
    """Authorize, charge and settle one confirmed explicit deletion."""
    consent = Consent(target, DeleteBudget(1, 30), confirmed=True)
    with writer(bound.root) as owner:
        intent = begin(owner, decided(owner, bound.account, at), consent)
        assert isinstance(intent, Deletion)
        spent = debit(owner, decided(owner, bound.account, at + 1), intent, target)
        report = DeleteReport(Reply.DELETED)
        if target.kind is ResourceKind.INSTANCE:
            # An instance needs a listing without it; a volume's reply suffices.
            gone = replace(target, presence=Presence.ABSENT)
            report = DeleteReport(Reply.NOT_FOUND, gone)
        done = Receipt(spent, report)
        settle(owner, decided(owner, bound.account, at + 2), done)
    return intent


def absent(
    bound: Bound, target: TargetCheck, at: int = 10, *, forget: bool = False
) -> None:
    """Settle a verified absence; only a confirmed forget removes the record."""
    gone = replace(target, presence=Presence.ABSENT)
    with writer(bound.root) as owner:
        choice = decided(owner, bound.account, at)
        settle(owner, choice, Absence(gone, forget_confirmed=forget))
