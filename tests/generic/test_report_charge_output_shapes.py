#!/usr/bin/env python3
# Check the window, scope and text safety of charge output in both formats.
"""One captured clock, exact covered bounds, and provider text kept to one line."""

from dataclasses import replace
from datetime import timedelta

from common_render_facts import NOW
from common_render_rows import instance_row
from report_charge_support import WINDOW, both, charge, charge_report, charged, scope

from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.core.reports.report_output import (
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.providers.base.provider_failures import FailureCause


def test_window_scope_and_cause_are_exact_in_both_formats() -> None:
    row = instance_row()
    narrow = replace(WINDOW, start=WINDOW.start + timedelta(days=1))
    scoped = replace(
        scope(row, BillingState.FAILED), covered=narrow, cause=FailureCause.SERVER
    )
    unscoped = replace(scoped, kind=None, ref=None, covered=None, cause=None)
    document, text = both(charge_report(charged(row), billing=(scoped, unscoped)))
    assert document["charge_window"] == {
        "start": WINDOW.start.isoformat(),
        "end": WINDOW.end.isoformat(),
    }
    first, second = document["billing_coverage"]
    assert (first["kind"], first["id"]) == ("instance", "vast:1")
    assert first["covered"]["start"] == narrow.start.isoformat()
    assert first["cause"] == "server"
    assert (second["kind"], second["id"]) == (None, None)
    assert (second["covered"], second["cause"]) == (None, None)
    assert f"Requested window: {WINDOW.start.isoformat()} to" in text
    assert "instance vast:1" in text
    assert f"{narrow.start.isoformat()} to {narrow.end.isoformat()}" in text
    assert "| Cause" in text


def test_unknown_coverage_is_disclosed_not_guessed() -> None:
    row = instance_row()
    found = charge_report(
        charged(row, charge(row, "1"), partial=True, coverage=None),
        billing=(scope(row, BillingState.PARTIAL),),
    )
    document, text = both(found)
    assert document["resources"][0]["charges"]["coverage"] is None
    assert document["billing_coverage"][0]["cause"] is None
    assert "Cause" not in text


def test_opted_in_report_uses_the_captured_clock() -> None:
    row = instance_row()
    found = charge_report(charged(row))
    options = RenderOptions(
        mode=ReportMode.STATUS,
        as_json=True,
        now=NOW + timedelta(hours=5),
    )
    shown = render_report(found, options).text
    assert f'"report_time": "{WINDOW.end.isoformat()}"' in shown


def test_provider_text_cannot_break_markdown_lines() -> None:
    row = instance_row()
    hostile = charge(row, "3", record_id="a|b\nc`d")
    document, text = both(charge_report(charged(row, hostile)))
    record = document["resources"][0]["charges"]["records"][0]
    assert record["provider_record_id"] == "a|b\nc`d"
    line = next(line for line in text.splitlines() if "ledger compute" in line)
    assert "\\n" in line
