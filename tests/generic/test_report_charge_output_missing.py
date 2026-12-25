#!/usr/bin/env python3
# Check the wording for a resource with no charge amounts, with make pytest.
"""None shown yet is said only where the provider's list held nothing."""

from dataclasses import replace

import pytest
from common_render_rows import instance_row
from report_charge_support import both, charge, charge_report, charged, scope

from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.core.reports.report_charge_types import ChargeSource


@pytest.mark.parametrize(
    ("state", "none_listed", "note"),
    [
        (
            BillingState.UNAVAILABLE,
            True,
            "None shown yet by the provider (state unavailable); this is not zero.",
        ),
        (
            BillingState.UNAVAILABLE,
            False,
            "No amounts were retrieved (state unavailable); this is not zero.",
        ),
        (
            BillingState.FAILED,
            False,
            "No amounts were retrieved (state failed); this is not zero.",
        ),
    ],
    ids=["none-listed", "unavailable", "failed"],
)
def test_the_note_says_no_more_than_the_read_showed(
    state: BillingState, *, none_listed: bool, note: str
) -> None:
    row = instance_row()
    entry = replace(scope(row, state), none_listed=none_listed)
    found = charge_report(charged(row, partial=True), billing=(entry,))
    document, text = both(found)
    assert note in text.splitlines()
    assert "none_listed" not in document["billing_coverage"][0]


def test_incidental_charges_are_shown_although_the_ledger_lists_none() -> None:
    row = instance_row()
    kept = charge(row, "2", source=ChargeSource.INCIDENTAL)
    entry = replace(scope(row, BillingState.UNAVAILABLE), none_listed=True)
    found = charge_report(charged(row, kept, partial=True), billing=(entry,))
    _, text = both(found)
    assert "incidental compute: 2 USD" in text
    assert "None shown yet" not in text
