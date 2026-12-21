#!/usr/bin/env python3
# Exercise charges that fall in a repeated local hour, judged by instant.
"""Two folds of one wall time are distinct instants, never merged or reversed."""

from datetime import UTC, datetime, timedelta

from charge_evidence_fixtures import charge, evidence, ledger
from repeated_hour import RepeatedHour

from compute_ops.providers.base.provider_ledger import ChargeWindow

FIRST = datetime(2026, 11, 1, 1, 30, tzinfo=RepeatedHour())
SECOND = FIRST.replace(fold=1)
BOUND = datetime(2026, 11, 1, 6, tzinfo=UTC)
SPAN = ChargeWindow(start=BOUND - timedelta(hours=1), end=BOUND + timedelta(hours=1))
TAIL = ChargeWindow(start=BOUND, end=BOUND + timedelta(hours=1))


def test_both_folds_of_one_wall_time_stay_distinct_utc_postings() -> None:
    both = ledger(
        charge(start=FIRST, record_id="a"), charge(start=SECOND, record_id="b")
    )
    result = evidence(found=both, window=SPAN)
    assert result is not None
    assert [r.charge.start for r in result.records] == [
        datetime(2026, 11, 1, 5, 30, tzinfo=UTC),
        datetime(2026, 11, 1, 6, 30, tzinfo=UTC),
    ]
    assert not result.partial


def test_a_period_across_the_fold_is_one_real_hour() -> None:
    result = evidence(found=ledger(charge(start=FIRST, end=SECOND)), window=SPAN)
    assert result is not None
    (record,) = result.records
    assert record.charge.end - record.charge.start == timedelta(hours=1)
    assert not result.partial


def test_a_reversed_fold_period_is_rejected_without_hiding_neighbours() -> None:
    reversed_fold = charge(start=SECOND, end=FIRST, record_id="bad")
    good = charge(start=BOUND, record_id="good")
    result = evidence(found=ledger(reversed_fold, good), window=SPAN)
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["good"]
    assert result.partial


def test_folds_fall_on_opposite_sides_of_the_same_half_open_boundary() -> None:
    both = ledger(
        charge(start=FIRST, record_id="a"), charge(start=SECOND, record_id="b")
    )
    result = evidence(found=both, window=TAIL)
    assert result is not None
    assert [r.charge.provider_record_id for r in result.records] == ["b"]
    assert not result.partial


def test_a_fold_period_across_the_boundary_is_not_prorated() -> None:
    result = evidence(found=ledger(charge(start=FIRST, end=SECOND)), window=TAIL)
    assert result is not None
    assert result.records == ()
    assert result.partial
