#!/usr/bin/env python3
# Exercise postings without IDs: merged across sources, never summed within one.
"""Identical ID-less repeats in one source are uncertain; known IDs dedup freely."""

from decimal import Decimal

from charge_evidence_fixtures import charge, evidence, ledger

from compute_ops.core.reports.report_charge_types import ChargeSource


def test_id_less_repeats_in_one_ledger_keep_one_amount_and_stay_partial() -> None:
    twin = charge(record_id=None, amount=Decimal(4))
    result = evidence(found=ledger(twin, twin))
    assert result is not None
    assert [r.charge.amount for r in result.records] == [Decimal(4)]
    assert result.partial


def test_id_less_repeats_in_the_incidental_feed_stay_partial() -> None:
    twin = charge(record_id=None)
    result = evidence(incidental=(twin, twin), found=ledger())
    assert result is not None
    assert len(result.records) == 1
    assert result.partial


def test_one_id_less_posting_per_source_is_one_complete_posting() -> None:
    result = evidence(
        incidental=(charge(record_id=None),), found=ledger(charge(record_id=None))
    )
    assert result is not None
    assert [r.source for r in result.records] == [ChargeSource.LEDGER]
    assert not result.partial


def test_two_ledger_id_less_postings_and_one_incidental_id_stay_partial() -> None:
    twin = charge(record_id=None)
    result = evidence(incidental=(charge(),), found=ledger(twin, twin))
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["a"]
    assert result.partial


def test_a_named_and_an_id_less_posting_in_one_ledger_stay_partial() -> None:
    result = evidence(found=ledger(charge(), charge(record_id=None)))
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["a"]
    assert result.partial


def test_repeats_of_one_known_id_are_a_legitimate_single_posting() -> None:
    result = evidence(incidental=(charge(),), found=ledger(charge(), charge()))
    assert result is not None
    assert [r.source for r in result.records] == [ChargeSource.LEDGER]
    assert not result.partial
