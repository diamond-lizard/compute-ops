#!/usr/bin/env python3
# Check that charges render without inventing zeros or hiding gaps.
"""Absent amounts stay absent; partial and failed results never read as empty."""

import pytest
from common_render_facts import instance_quote
from common_render_rows import foreign, instance_row, unrecorded
from report_charge_support import both, charge, charge_report, charged, scope

from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.core.reports.report_charge_types import ChargeSource


def test_confirmed_empty_differs_from_actual_zero() -> None:
    empty, zero = instance_row("1"), instance_row("2")
    found = charge_report(
        charged(empty),
        charged(zero, charge(zero, "0")),
        billing=(scope(empty, BillingState.AVAILABLE),),
    )
    document, text = both(found)
    first, second = (row["charges"] for row in document["resources"])
    assert first["records"] == []
    assert first["partial"] is False
    assert [r["amount"] for r in second["records"]] == ["0"]
    assert "No charges were recorded" in text
    assert "ledger compute: 0 USD" in text


@pytest.mark.parametrize(
    "state", [BillingState.PARTIAL, BillingState.UNAVAILABLE, BillingState.FAILED]
)
def test_incomplete_state_with_no_records_is_not_zero(state: BillingState) -> None:
    row = instance_row()
    found = charge_report(charged(row, partial=True), billing=(scope(row, state),))
    document, text = both(found)
    assert document["billing_coverage"][0]["state"] == state.value
    assert document["resources"][0]["charges"]["partial"] is True
    assert "this is not zero" in text
    assert "No charges were recorded" not in text
    assert "Amounts may be incomplete." in text


def test_failed_query_keeps_incidental_positive() -> None:
    row = instance_row()
    kept = charge(row, "1.25", source=ChargeSource.INCIDENTAL)
    found = charge_report(
        charged(row, kept, partial=True),
        billing=(scope(row, BillingState.FAILED),),
    )
    document, text = both(found)
    record = document["resources"][0]["charges"]["records"][0]
    assert (record["source"], record["amount"]) == ("incidental", "1.25")
    assert document["billing_coverage"][0]["state"] == "failed"
    assert "incidental compute: 1.25 USD" in text


def test_null_for_foreign_unrecorded_and_without_window() -> None:
    rows = (foreign(instance_row("1")), unrecorded(instance_row("2")))
    found = charge_report(*rows, window=None)
    document, text = both(found)
    assert [row["charges"] for row in document["resources"]] == [None, None]
    assert document["charge_window"] is None
    assert "## Charges" not in text
    assert "No actual charges" not in text


def test_ordinary_status_shows_incidental_without_window() -> None:
    row = instance_row()
    kept = charge(row, "2", source=ChargeSource.INCIDENTAL)
    document, text = both(charge_report(charged(row, kept), window=None))
    assert document["resources"][0]["charges"]["records"][0]["amount"] == "2"
    assert "Requested window" not in text
    assert "incidental compute: 2 USD" in text


def test_estimates_stay_separate_from_charges() -> None:
    row = instance_row(quote=instance_quote())
    found = charge_report(charged(row, charge(row, "7.25")))
    document, text = both(found)
    resource = document["resources"][0]
    assert resource["estimate"] is not None
    assert resource["estimate"]["amount"] != "7.25"
    assert resource["charges"]["records"][0]["amount"] == "7.25"
    assert "compute estimate:" in text
    assert "ledger compute: 7.25 USD" in text
