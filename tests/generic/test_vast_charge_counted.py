#!/usr/bin/env python3
# Check what a counted period changes: the filter, the evidence and the text.
"""A ledger's counted days replace the requested window, and dates stay visible."""

import json
from dataclasses import replace
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from charge_evidence_fixtures import charge, evidence, hour, ledger
from common_render_rows import volume_row
from fake_transport import ScriptedTransport, ok
from report_charge_support import both, charge_report, scope
from vast_ledger_fixtures import CLOSES, DAYS, END, FIRST, OPENS, REF, START, page
from vast_ledger_fixtures import ledger as read_ledger

from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.core.reports.report_charge_evidence import charge_evidence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_ledger import (
    ChargeLedger,
    ChargeWindow,
    LedgerCoverage,
)

# A report time of exactly midnight, whose new day is still counted.
MIDNIGHTS = ChargeWindow(start=OPENS, end=CLOSES)
ROW: dict[str, object] = {**FIRST, "amount": -1.25}
DATED = f"- ledger contract: -$1.25, {OPENS.isoformat()} to {CLOSES.isoformat()}"


def _rendered(found: ChargeLedger) -> tuple[object, list[str]]:
    held = charge_evidence(REF, ResourceKind.VOLUME, (), found, MIDNIGHTS)
    row = replace(volume_row(REF.native_id), charges=held)
    entry = replace(
        scope(row, BillingState.PARTIAL),
        covered=None if held is None else held.coverage,
    )
    report = charge_report(row, billing=(entry,), window=MIDNIGHTS)
    document, text = both(report)
    return document["resources"][0]["charges"]["coverage"], text.splitlines()


def test_a_midnight_window_counts_its_end_day_and_the_row_keeps_its_dates() -> None:
    transport = ScriptedTransport([ok(page(ROW, count=1))])
    found = read_ledger(transport, MIDNIGHTS)
    query = parse_qs(urlsplit(transport.requests[0].url).query)
    assert json.loads(query["select_filters"][0])["day"] == {"gte": START, "lte": END}
    assert found.counted == DAYS
    coverage, lines = _rendered(found)
    assert coverage == {
        "start": DAYS.start.isoformat(),
        "end": DAYS.end.isoformat(),
    }
    assert DATED in lines


def test_a_broken_read_shows_its_rows_dates_and_no_covered_interval() -> None:
    first = page(ROW, count=2, cursor="next")
    transport = ScriptedTransport([ok(first), ok(page(count=2))])
    coverage, lines = _rendered(read_ledger(transport, MIDNIGHTS))
    assert coverage is None
    assert "Covered interval: not established." in lines
    assert DATED in lines


def test_a_counted_period_also_judges_incidental_charges() -> None:
    early = charge(amount=Decimal(3), start=hour(-6), end=hour(-5))
    days = ChargeWindow(start=hour(-24), end=hour(24))
    without = ledger(coverage=LedgerCoverage.PARTIAL)
    for found, kept in ((without, []), (replace(without, counted=days), [early])):
        result = evidence(incidental=(early,), found=found)
        assert result is not None
        assert [item.charge for item in result.records] == kept
