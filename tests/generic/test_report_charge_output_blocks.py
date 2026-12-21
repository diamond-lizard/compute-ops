#!/usr/bin/env python3
# Check which resources get a charge block and how each is identified.
"""A withheld or partial result keeps its block; a shared ID names its kind."""

from common_render_rows import instance_row, volume_row
from report_charge_support import both, charge, charge_report, charged, scope

from compute_ops.core.reports.report_billing_types import BillingState


def test_partial_without_scoped_state_keeps_an_unknown_block() -> None:
    row = instance_row()
    document, text = both(charge_report(charged(row, partial=True), window=None))
    found = document["resources"][0]["charges"]
    assert (found["records"], found["partial"]) == ([], True)
    assert "coverage is incomplete. This is not zero." in text
    assert "No charges were recorded" not in text
    assert "Amounts may be incomplete." in text


def test_complete_empty_without_state_shows_no_block() -> None:
    row = instance_row()
    document, text = both(charge_report(charged(row), window=None))
    assert document["resources"][0]["charges"]["records"] == []
    assert "## Charges" not in text


def test_instance_and_volume_sharing_an_id_stay_distinct() -> None:
    instance, volume = instance_row("1"), volume_row("1")
    found = charge_report(
        charged(instance, charge(instance, "1")),
        charged(volume, charge(volume, "2")),
        billing=(scope(instance, BillingState.AVAILABLE),),
    )
    document, text = both(found)
    assert [row["kind"] for row in document["resources"]] == ["instance", "volume"]
    assert "### instance ` vast:1 `" in text
    assert "### volume ` vast:1 `" in text
