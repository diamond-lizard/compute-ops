#!/usr/bin/env python3
# Exercise charge evidence attribution and provenance offline.
"""Charge evidence keeps attribution, completeness and provenance apart."""

from decimal import Decimal

import pytest
from charge_evidence_fixtures import WINDOW, charge, evidence, hour, ledger

from compute_ops.core.reports.report_charge_types import ChargeSource
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_ledger import LedgerCoverage


def test_nothing_for_the_resource_is_not_an_empty_result() -> None:
    assert evidence() is None
    assert evidence(incidental=(charge(kind=ResourceKind.INSTANCE),)) is None
    assert evidence(window=None, found=ledger(charge())) is None


def test_ordinary_status_shows_incidental_facts_without_completeness() -> None:
    result = evidence(
        incidental=(charge(),), found=ledger(charge(record_id="z")), window=None
    )
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["a"]
    assert result.partial
    assert result.coverage is None


def test_available_empty_ledger_is_confirmed_and_known_zero_stays_zero() -> None:
    empty = evidence(found=ledger())
    assert empty is not None
    assert empty.records == ()
    assert empty.complete
    assert empty.coverage == WINDOW
    zero = evidence(found=ledger(charge(amount=Decimal(0))))
    assert zero is not None
    assert [r.charge.amount for r in zero.records] == [Decimal(0)]
    assert zero.complete


@pytest.mark.parametrize(
    ("start", "end", "kept", "partial"),
    [
        (0, 0, True, False),
        (24, 24, False, False),
        (-3, -3, False, False),
        (0, 24, True, False),
        (-1, 0, False, False),
        (23, 25, False, True),
        (-1, 1, False, True),
    ],
)
def test_window_drops_outsiders_and_never_prorates_straddlers(
    start: int, end: int, *, kept: bool, partial: bool
) -> None:
    result = evidence(found=ledger(charge(start=hour(start), end=hour(end))))
    assert result is not None
    assert bool(result.records) is kept
    assert result.partial is partial


def test_failed_ledger_keeps_eligible_incidental_positives() -> None:
    result = evidence(
        incidental=(charge(amount=Decimal(7)),),
        found=ledger(coverage=LedgerCoverage.FAILED),
    )
    assert result is not None
    assert [r.charge.amount for r in result.records] == [Decimal(7)]
    assert [r.source for r in result.records] == [ChargeSource.INCIDENTAL]
    assert result.partial


def test_ledger_for_another_kind_is_a_fault_but_incidental_is_ignored() -> None:
    other = charge(kind=ResourceKind.INSTANCE, record_id="o")
    faulty = evidence(found=ledger(other, charge()))
    assert faulty is not None
    assert [r.charge.provider_record_id for r in faulty.records] == ["a"]
    assert faulty.partial
    ignored = evidence(incidental=(other, charge()), found=ledger())
    assert ignored is not None
    assert [r.charge.provider_record_id for r in ignored.records] == ["a"]
    assert not ignored.partial
