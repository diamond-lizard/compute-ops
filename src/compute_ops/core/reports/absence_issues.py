#!/usr/bin/env python3
# Classify recorded resources that a complete, verified listing no longer shows.
"""Absence needs a bound, verified provider and a complete listing of that kind."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.destroy_issues import ACKNOWLEDGED, awaited
from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.resource_keys import key_of, kinds
from compute_ops.core.reports.unseen_issues import never_shown
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.reports.inventory_results import (
        AccountInventory,
        ProviderInventory,
    )
    from compute_ops.core.reports.resource_keys import Key, Listing
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.resources import Resource

type Surveyed = set[tuple[str, ResourceKind]]
ADVICE = "Confirm at the provider that it is gone, then resolve its stale record."
MARKED = "A destruction was requested; the record does not prove a delete was sent."
DELETED = (
    "The provider acknowledged the deletion and no longer lists the instance; "
    "destroy-instance records it as deleted and sends nothing."
)


def _supports_absence(provider: ProviderInventory, result: Listing) -> bool:
    verified = provider.account is not None and provider.fault is None
    return verified and provider.bound and result.coverage is Coverage.COMPLETE


def surveyed(inventory: AccountInventory) -> Surveyed:
    """Name each provider and kind whose listing may support absence."""
    return {
        (provider.name, kind)
        for provider in inventory.providers
        for kind, result in kinds(provider)
        if _supports_absence(provider, result)
    }


def _issue(item: Resource, request: Deletion | None) -> Issue:
    target = item.target
    named = IssueType.UNEXPECTED_DISAPPEARANCE
    if request is not None:
        named = IssueType.GONE_AFTER_DESTROY
    acked = request is not None and awaited(request)
    return Issue(
        named,
        provider=target.identity.provider,
        kind=target.kind,
        ref=target.identity,
        attempt_id=item.attempt_id,
        operation_id=None if request is None else request.op_id,
        delete_id=None if request is None else request.delete_id,
        at=None if request is None else request.authorized_at,
        stage=ACKNOWLEDGED if acked else None,
        action=ADVICE if request is None else DELETED if acked else MARKED,
    )


def disappearances(
    inventory: AccountInventory, live: dict[Key, str | None], asked: dict[Key, Deletion]
) -> Iterator[Issue]:
    """Report recorded resources absent from a listing that could show them.

    An unseen instance which is not listed is named as such, never as gone,
    whether or not the listing is complete.
    """
    evidence = inventory.evidence
    complete = surveyed(inventory)
    pending = evidence.inventory.facts.unseen_instances
    yield from never_shown(pending, live)
    unseen = {key_of(i.instance, ResourceKind.INSTANCE) for i in pending}
    # Any unresolved acknowledgement counts, as it does when the state settles.
    awaiting = {
        key_of(d.identity, d.kind): d
        for work in evidence.operations
        for d in work.work.deletions
        if awaited(d)
    }
    for item in evidence.inventory.resources:
        target = item.target
        key = key_of(target.identity, target.kind)
        if (key[0], target.kind) not in complete or key in live or key in unseen:
            continue
        if not any(
            work.deleting(target.identity, target.kind) for work in evidence.operations
        ):
            yield _issue(item, awaiting.get(key, asked.get(key)))
