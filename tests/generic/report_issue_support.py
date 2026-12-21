#!/usr/bin/env python3
# Build labelled listings, real released attempts and in-flight deletes for issue tests.
"""Disposable installations only; each provider answer is a scripted listing."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from operation_support import start, update
from report_inventory_rows import inst, vol
from resource_fixtures import live
from state_fixtures import decided
from state_support import ACCOUNT

from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.reports.resource_issues import resource_issues
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.operations import begin
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.settlement import release_attempt

if TYPE_CHECKING:
    from pathlib import Path

    from report_inventory_support import Script
    from state_fixtures import Bound

    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo

PREFIX: Final = "compute_ops"
OURS: Final = f"{PREFIX}_" + "ab" * 16
THEIRS: Final = "someone_else_" + "ab" * 16


def seen_instance(
    native: str, label: str | None = None, provider: str = "vast"
) -> InstanceInfo:
    """List an instance with only its identity and label known."""
    return replace(inst(provider, native), label=label)


def seen_volume(
    native: str, label: str | None = None, provider: str = "vast"
) -> VolumeInfo:
    """List a volume with only its identity and label known."""
    return replace(vol(provider, native), label=label)


def issues_for(root: Path, *scripts: Script) -> tuple[Issue, ...]:
    """Collect one bracketed inventory and classify it for the tool's prefix."""
    found = collect_inventory(root, tuple(script.source() for script in scripts))
    return resource_issues(found, PREFIX)


def shape(found: tuple[Issue, ...]) -> list[tuple[object, ...]]:
    """Reduce issues to type, kind and qualified ID, in report order."""
    return [(item.type, item.kind, item.ref) for item in found]


def released(root: Path) -> Attempt:
    """Create an instance attempt and release it through the settlement path."""
    with writer(root) as owner:
        sent = start(owner)
        answer = Settlement(
            sent.attempt_id,
            sent.quote.kind,
            sent.label,
            negative=True,
            decision=ReleaseReason.SETTLEMENT,
        )
        with update(owner) as db:
            release_attempt(db, ACCOUNT, answer, 3)
    return sent


def delete_in_flight(owner: WriterLock, bound: Bound, item: Resource) -> Deletion:
    """Authorize and charge one delete, leaving it in flight under this owner."""
    target = live(item)
    consent = Consent(target, DeleteBudget(1, 30), confirmed=True)
    intent = begin(owner, decided(owner, bound.account, 10), consent)
    assert isinstance(intent, Deletion)
    debit(owner, decided(owner, bound.account, 11), intent, target)
    return intent
