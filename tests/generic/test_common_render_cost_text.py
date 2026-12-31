#!/usr/bin/env python3
# Check the markdown cost columns and basis notes for the same facts.
"""Dashes mark foreign rows; notes add periods and sizes, not repeated rates."""

from common_cost_rows import adopted_volume, rented
from common_render_rows import foreign
from common_render_support import Parts, report
from common_render_text_support import markdown, table_rows

from compute_ops.core.reports.report_types import ForeignRows


def test_markdown_shows_the_same_facts_and_dashes_for_foreign_rows() -> None:
    shown = ForeignRows("vast", 1, partial=False, rows=(foreign(rented()),))
    rows = (rented(), adopted_volume("2", 10), adopted_volume("3", None))
    text = markdown(report(Parts(resources=rows, other=(shown,))))
    instance, volume, unsized = table_rows(text, "Resources")
    assert (instance["Est. inbound"], instance["Est. outbound"]) == ("2.0 USD", "-")
    assert instance["Current compute"] == "9/hour USD"
    assert (instance["Current inbound"], instance["Current outbound"]) == (
        "0/GB USD",
        "unknown",
    )
    assert (volume["Monthly (accepted)"], volume["Monthly (current)"]) == (
        "-",
        "3.0 USD",
    )
    assert (volume["Current storage"], unsized["Monthly (current)"]) == (
        "0.3/GB/month USD",
        "-",
    )
    (other,) = table_rows(text, "Other resources")
    assert other["Current compute"] == other["Est. inbound"] == "-"


def test_cost_basis_notes_give_periods_usage_sizes_and_partial_totals() -> None:
    rows = (rented(), adopted_volume("2", 10), adopted_volume("3", None))
    text = markdown(report(Parts(resources=rows)))
    assert "vast:1 inbound estimate: 2.0 USD for 20 GB at 0.1/GB USD, " in text
    assert "vast:1 compute estimate: 1.0 USD, " in text
    note = "vast:2 storage projection (current_price_per_gb_month)"
    assert f"{note}: 3.0 USD per month for 10 GiB\n" in text
    assert "partial, 1 volume(s) without a comparable projection" in text
    assert "9/hour" not in text.split("## Cost basis")[1]
