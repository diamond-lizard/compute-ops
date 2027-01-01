#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_prior_found.py
"""Cleanup lines and late labels of earlier rentals say how to delete, once."""

import pytest
from rent_prior_support import (
    AFTER,
    DISK,
    DROP_DISK,
    DROP_MACHINE,
    LEFT,
    LEFT_DISK,
    MACHINE,
    origin,
    said,
    work,
)

from compute_ops.core.rental_cleanup_report import CleanupResult
from compute_ops.core.rental_recovery_report import Handled, Late, Recovery
from compute_ops.core.rental_resource_report import resources
from compute_ops.core.state.release_evidence import Release, ReleaseReason
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind

ANY_USER = ", only after every instance using it is gone"


def test_a_cleaned_up_rental_names_each_survivor_once() -> None:
    reports = resources(work(origin(MACHINE), origin(DISK)), "compute-ops")
    cleanup = CleanupResult(
        ready=False,
        adopted=(),
        results=(),
        observation=None,
        late=None,
        ticket=None,
        lock_held=False,
        resources=reports,
    )
    item = Handled("op-1", cleanup=cleanup, resources=reports)
    assert said(Recovery((item,))) == [
        "Earlier rental op-1:",
        f"  {LEFT}{DROP_MACHINE}",
        f"  {LEFT_DISK}{DROP_DISK}{AFTER}",
    ]


def test_a_late_match_gets_a_command() -> None:
    cleanup = CleanupResult(
        ready=False,
        adopted=(),
        results=(),
        observation=None,
        late=Target(MACHINE, ResourceKind.INSTANCE, "lbl"),
        ticket=None,
        lock_held=False,
    )
    assert said(Recovery((Handled("op-1", cleanup=cleanup),))) == [
        "Earlier rental op-1:",
        f"  Late match, not adopted: vast:7421{DROP_MACHINE}",
    ]


@pytest.mark.parametrize(
    ("kind", "found", "advice"),
    [
        (ResourceKind.INSTANCE, MACHINE, DROP_MACHINE),
        (ResourceKind.VOLUME, DISK, f"{DROP_DISK}{ANY_USER}"),
    ],
)
def test_a_released_label_seen_again_gets_a_command(
    kind: ResourceKind, found: ResourceId, advice: str
) -> None:
    release = Release("a-1", 1, ReleaseReason.SETTLEMENT)
    line = (
        f"Released {kind.value} label lbl (attempt a-1, {release.reason.value}) now "
        f"exists as vast:{found.native_id}; this run did not adopt it{advice}"
    )
    assert said(Recovery(late=(Late(kind, "lbl", found, release),))) == [line]
