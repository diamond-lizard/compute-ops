#!/usr/bin/env python3
# Check the disclosure: exact accepted rates, labels, steps, scope and account facts.
"""Rates come only from accepted terms; unknown or manual records add no figures."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from attempt_support import INSTANCE, VOLUME
from restore_compare_exposure import delete, exposure, unreadable
from restore_compare_support import NEW, PROVIDER, attempt, attempt_id, create, fresh

from compute_ops.core.recovery.preflight_charges import Charge, possible_charges
from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_preview import Scope, preview
from compute_ops.core.recovery.preflight_steps import Step, StepKind
from compute_ops.core.recovery.preflight_types import ResourceTerms
from compute_ops.core.state.resources import Provenance, Resource, Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind

SCOPE = Scope(
    source=Path("/backups/one"),
    destination=Path("/state/active"),
    preserved=(Path("/state/backups"), Path("/state/lock")),
    snapshot_id="snapshot-1",
)


def test_instance_with_fresh_volume_lists_every_accepted_rate_unsummed() -> None:
    found = possible_charges(replace(create(1), volume=fresh(2, VOLUME)))
    assert [(c.label, c.item, c.amount, c.unit) for c in found] == [
        (
            attempt(1).label,
            "compute",
            Decimal("0.012345678901234567890123456789"),
            "hour",
        ),
        (attempt(1).label, "inbound", Decimal(0), "GB"),
        (attempt(2).label, "storage", Decimal("0.09"), "GB-month"),
        (attempt(2).label, "storage", Decimal("0.001"), "hour"),
    ]
    assert {c.currency for c in found} == {"USD"}


def test_blockers_name_exact_ids_labels_and_safe_steps() -> None:
    old, gone = create(1), delete(3)
    outgoing = exposure(
        creates=(old,), deletes=(gone,), unreadable_creates=(unreadable(2),)
    )
    shown = preview(compare(outgoing, exposure()), outgoing, SCOPE)
    assert shown.steps == (
        Step(kind=StepKind.SETTLE_ATTEMPT, argument=attempt_id(1)),
        Step(kind=StepKind.CHECK_UNKNOWN_CREATION, argument=attempt_id(2)),
        Step(kind=StepKind.RESOLVE_VOLUME, argument=f"{PROVIDER}:vol-3"),
        Step(kind=StepKind.PRESERVING_SNAPSHOT, argument=None),
    )
    assert shown.charges == possible_charges(old)
    assert shown.comparison.lost_creates[0].old.attempt.label == attempt(1).label


def test_scope_and_snapshot_identity_are_carried_unchanged() -> None:
    shown = preview(compare(exposure(), exposure()), exposure(), SCOPE)
    assert shown.scope is SCOPE
    assert shown.steps == ()
    assert shown.charges == ()


def test_account_change_shows_only_attributable_outgoing_rates() -> None:
    target = Target(ResourceId(PROVIDER, "i-1"), ResourceKind.INSTANCE, "mine")
    kept = Resource(target, Provenance.RENTAL, 5, attempt_id(1), 1)
    manual = Resource(
        Target(ResourceId(PROVIDER, "i-2"), ResourceKind.INSTANCE, "by-hand"),
        Provenance.MANUAL,
        6,
        None,
        2,
    )
    outgoing = replace(
        exposure(),
        resources=(kept, manual),
        charges=(
            ResourceTerms(resource=kept, quote=INSTANCE),
            ResourceTerms(resource=manual, quote=None),
        ),
    )
    found = compare(outgoing, exposure(accounts=((PROVIDER, NEW),)))
    (account,) = preview(found, outgoing, SCOPE).accounts
    assert account.resources == (kept, manual)
    assert {c.label for c in account.charges} == {"mine"}
    assert all(isinstance(c, Charge) for c in account.charges)
