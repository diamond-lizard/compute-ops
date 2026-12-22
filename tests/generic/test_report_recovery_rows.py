#!/usr/bin/env python3
# Check manual, retained and restored resources keep their original history.
"""Retention is shown as a disposition; readiness, terms and provenance stay as were."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_recovery_support import restored_incomplete
from adoption_support import FakePort
from recovery_report_support import (
    INSTANCE,
    disk,
    listing,
    live,
    manual_instance,
    retained_volume,
)
from report_recovery_support import build, document, markdown, part, row_of

from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from pathlib import Path

RATE = PublishedRate(amount=Decimal("0.5"), currency="USD", unit="hour")


def test_a_manual_instance_has_provenance_and_no_invented_terms(tmp_path: Path) -> None:
    bound, found = manual_instance(tmp_path)
    shown = replace(live(found.target.label, None), compute_rate=RATE)
    report = build(bound.root, listing(bound.account, (shown,)))
    row = row_of(report)
    assert (row["provenance"], row["qualified_id"]) == ("manual", "vast:9")
    assert row["terms"] is None
    assert row["estimate"] is None
    assert row["current_rates"]["compute"]["amount"] == "0.5"
    assert row["history"]["retained"] is False
    assert "manual adoption" in part(markdown(report), "Resource history")


def test_a_retained_instance_stays_unready_with_its_original_record(
    tmp_path: Path,
) -> None:
    place, found = restored_incomplete(tmp_path)
    script = listing(place.bound.account, (live(found.target.label, None),))
    before = row_of(build(place.bound.root, script))
    assert before["history"] is None
    port = FakePort({(INSTANCE, "9"): found.target.label})
    run(place, port, named(INSTANCE, "9"), Operator().confirmation())
    report = build(place.bound.root, script)
    row = row_of(report)
    assert row["terms"] == before["terms"]
    assert row["provenance"] == before["provenance"] == "rental"
    kept = row["history"]
    assert (kept["retained"], kept["ready"]) == (True, False)
    assert kept["absent_evidence"] == ["SSH readiness", "host-key pin"]
    assert kept["retained_at"] is not None
    assert document(report)["recovery"]["active"] is True
    assert (report.issues, report.reconcile_exit) == ((), 0)
    block = part(markdown(report), "Resource history")
    assert "not ready" in block
    assert "no longer pending work" in block


def test_a_retained_restored_volume_keeps_its_terms_and_original_attempt(
    tmp_path: Path,
) -> None:
    place, attempt = retained_volume(tmp_path)
    report = build(
        place.bound.root, listing(place.bound.account, (), (disk(attempt.label),))
    )
    row = row_of(report)
    assert row["terms"] is not None
    assert row["history"]["attempt_id"] == attempt.attempt_id
    assert (row["history"]["restored_match"], row["history"]["retained"]) == (
        True,
        True,
    )
    assert row["history"]["absent_evidence"] == []
    assert row["history"]["ready"] is None
    assert "not ready" not in markdown(report)
    assert "settled a matching historical attempt" in markdown(report)
