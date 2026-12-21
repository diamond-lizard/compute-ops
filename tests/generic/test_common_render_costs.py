#!/usr/bin/env python3
# Check the JSON cost fields: rates, estimates, projections and totals.
"""Accepted facts keep their keys; new keys carry only what they add."""

from common_cost_rows import adopted_volume, rented
from common_render_rows import foreign, unrecorded
from common_render_support import Parts, decoded, report

from compute_ops.core.reports.report_types import ForeignRows


def test_json_keeps_accepted_keys_and_adds_transfer_and_current_fields() -> None:
    (found,) = decoded(report(Parts(resources=(rented(),))))["resources"]
    assert found["current_rates"] == {
        "compute": {"amount": "9", "currency": "USD", "unit": "hour"},
        "inbound": {"amount": "0", "currency": "USD", "unit": "GB"},
        "outbound": {"availability": "unknown"},
    }
    assert found["estimate"]["basis"] == "accepted_hourly_rate"
    inbound = found["transfer_estimates"]["inbound"]
    assert (inbound["amount"], inbound["rate"]) == ("2.0", "0.1")
    assert inbound["usage"] == {"amount": "20", "unit": "GB"}
    assert found["transfer_estimates"]["outbound"] is None
    assert (found["projection"], found["current_projection"]) == (None, None)


def test_json_costs_are_null_for_foreign_and_unrecorded_rows() -> None:
    shown = ForeignRows("vast", 1, partial=False, rows=(foreign(rented()),))
    found = decoded(report(Parts(resources=(unrecorded(rented()),), other=(shown,))))
    for row in (found["resources"][0], found["other_resources"][0]["rows"][0]):
        for key in ("current_rates", "transfer_estimates", "current_projection"):
            assert row[key] is None
        assert (row["terms"], row["estimate"], row["projection"]) == (None,) * 3


def test_json_adopted_volume_projects_at_the_current_rate_with_partial_totals() -> None:
    rows = (adopted_volume("1", 10), adopted_volume("2", None))
    found = decoded(report(Parts(resources=rows)))
    sized, unsized = found["resources"]
    assert sized["projection"] is None
    assert sized["current_projection"]["amount"] == "3.0"
    assert sized["current_rates"]["storage"]["unit"] == "GB/month"
    assert unsized["current_projection"] is None
    (total,) = found["cost_totals"]
    assert (total["basis"], total["amount"]) == ("current_price_per_gb_month", "3.0")
    assert (total["included"], total["missing"], total["partial"]) == (1, 1, True)


def test_json_has_no_totals_without_evidence() -> None:
    assert decoded(report(Parts(resources=(rented(),))))["cost_totals"] == []
