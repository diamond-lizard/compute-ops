#!/usr/bin/env python3
# Check that each changed durable fact or volume link blocks replacement by name.
"""Unknowns are never enriched and linked volume evidence is kept exactly."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from attempt_support import COMPUTE, INSTANCE, VOLUME
from restore_compare_exposure import exposure
from restore_compare_support import attempt, create, existing, fresh

from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_compare_types import Field
from compute_ops.core.state.terms import VolumeTerms

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_types import CreateExposure, VolumeLink


def differs(old: CreateExposure, new: CreateExposure) -> tuple[Field, ...]:
    """Name the fields of the single lost create, asserting there is one."""
    result = compare(exposure(creates=(old,)), exposure(creates=(new,)))
    assert len(result.lost_creates) == 1
    return result.lost_creates[0].differs


def test_each_changed_durable_fact_is_named() -> None:
    old = create(1)
    base = old.attempt
    terms = replace(COMPUTE, disk_gb=65)
    changes = {
        Field.LABEL: replace(base, label="ops_" + "f" * 32),
        Field.OPERATION: replace(base, op_id="other"),
        Field.OFFER: replace(base, quote=replace(INSTANCE, handle="offer:002")),
        Field.TERMS: replace(base, quote=replace(INSTANCE, terms=terms)),
        Field.DISCOVERY: replace(base, candidate_id="candidate"),
    }
    for field, changed in changes.items():
        assert differs(old, replace(old, attempt=changed)) == (field,), field


def test_known_candidate_cannot_be_dropped_or_replaced() -> None:
    known = replace(create(1), attempt=attempt(1, candidate_id="c-1"))
    other = replace(create(1), attempt=attempt(1, candidate_id="c-2"))
    assert differs(known, create(1)) == (Field.DISCOVERY,)
    assert differs(known, other) == (Field.DISCOVERY,)


def test_volume_terms_are_compared_exactly() -> None:
    old = create(1, VOLUME)
    terms = VolumeTerms(9, Decimal("0.09"), Decimal("0.001"), 20)
    new = replace(old, attempt=replace(old.attempt, quote=replace(VOLUME, terms=terms)))
    assert differs(old, new) == (Field.TERMS,)


@pytest.mark.parametrize("link", [fresh(2, VOLUME), existing("vol-9")])
def test_linked_volume_evidence_must_be_kept_exactly(link: VolumeLink) -> None:
    old = replace(create(1), volume=link)
    assert not compare(exposure(creates=(old,)), exposure(creates=(old,))).blocked
    other = existing("vol-8") if link.volume is None else fresh(2, VOLUME)
    for new_link in (None, other):
        assert differs(old, replace(old, volume=new_link)) == (Field.VOLUME_LINK,)


def test_a_new_link_is_not_enrichment() -> None:
    old = create(1)
    assert differs(old, replace(old, volume=fresh(2, VOLUME))) == (Field.VOLUME_LINK,)


def test_instance_and_fresh_volume_attempts_are_judged_separately() -> None:
    instance = replace(create(1), volume=fresh(2, VOLUME))
    volume = create(2, VOLUME)
    result = compare(
        exposure(creates=(instance, volume)), exposure(creates=(instance,))
    )
    assert [c.old for c in result.lost_creates] == [volume]
