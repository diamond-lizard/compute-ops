#!/usr/bin/env python3
# Exercise duplicate, conflicting and malformed charges offline.
"""Duplicate, conflicting and malformed charges never inflate an amount."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from charge_evidence_fixtures import charge, evidence, hour, ledger

from compute_ops.core.reports.report_charge_types import ChargeSource

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_ledger import Charge


def test_identical_record_from_both_sources_counts_once_with_ledger_source() -> None:
    result = evidence(incidental=(charge(),), found=ledger(charge()))
    assert result is not None
    assert [r.source for r in result.records] == [ChargeSource.LEDGER]
    assert not result.partial


def test_one_missing_id_merges_and_keeps_the_known_id() -> None:
    result = evidence(incidental=(charge(record_id=None),), found=ledger(charge()))
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["a"]
    assert not result.partial


def test_same_id_with_different_amounts_is_withheld_but_not_hidden() -> None:
    result = evidence(
        incidental=(charge(amount=Decimal(9)),),
        found=ledger(charge(), charge(record_id="b", start=hour(3))),
    )
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["b"]
    assert result.partial


def test_overlap_in_one_category_is_withheld_and_other_categories_are_kept() -> None:
    first = charge(start=hour(0), end=hour(10))
    second = charge(start=hour(5), end=hour(15), record_id="b")
    other = charge(start=hour(5), end=hour(15), record_id="c", category="storage")
    euro = charge(start=hour(5), end=hour(15), record_id="d", currency="EUR")
    result = evidence(found=ledger(first, second, other, euro))
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["d", "c"]
    assert result.partial


def test_consecutive_periods_and_credits_are_all_kept() -> None:
    first = charge(start=hour(0), end=hour(12))
    second = charge(start=hour(12), end=hour(24), record_id="b", amount=Decimal(-2))
    result = evidence(found=ledger(second, first))
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["a", "b"]
    assert not result.partial


@pytest.mark.parametrize(
    "bad",
    [
        charge(amount=Decimal("NaN"), record_id="x"),
        charge(amount=Decimal("Infinity"), record_id="x"),
        charge(currency="usd", record_id="x"),
        charge(category="", record_id="x"),
        charge(start=hour(5), end=hour(4), record_id="x"),
        charge(record_id=""),
    ],
)
def test_malformed_records_are_dropped_and_neighbours_survive(bad: Charge) -> None:
    good = charge(start=hour(8), record_id="g")
    result = evidence(found=ledger(bad, good))
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["g"]
    assert result.partial
