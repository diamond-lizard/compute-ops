#!/usr/bin/env python3
# Exercise exact window attribution of Vast charges offline.
"""Vast charges are attributed to a half-open window exactly, not prorated."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from fake_transport import ScriptedTransport, ok
from vast_ledger_fixtures import END, FIRST, START, WINDOW, ledger, page

from compute_ops.providers.base.provider_ledger import ChargeWindow, LedgerCoverage


def row(name: str, amount: object, start: int, end: int) -> dict[str, object]:
    """Derive a matching volume posting with explicit bounds."""
    return {**FIRST, "id": name, "amount": amount, "start": start, "end": end}


def test_stamp_boundaries_are_half_open_and_straddlers_are_not_prorated() -> None:
    rows = (
        FIRST,
        row("tail", 3, END - 100, END),
        row("edge", 4, END, END),
        row("cross", 7, END - 10, END + 10),
        row("early", 8, START - 10, START - 10),
    )
    transport = ScriptedTransport([ok(page(*rows, count=len(rows)))])
    found = ledger(transport)
    assert found.coverage is LedgerCoverage.PARTIAL
    assert found.covered is None
    assert [c.amount for c in found.charges] == [Decimal(0), Decimal(3)]


def test_fractional_bounds_floor_on_the_wire_but_filter_exactly_locally() -> None:
    half = timedelta(milliseconds=500)
    window = ChargeWindow(
        start=datetime.fromtimestamp(START, UTC) + half,
        end=datetime.fromtimestamp(END, UTC) + half,
    )
    late = row("late", 2, END, END)
    transport = ScriptedTransport([ok(page(FIRST, late, count=2))])
    found = ledger(transport, window)
    query = parse_qs(urlsplit(transport.requests[0].url).query)
    day = json.loads(query["select_filters"][0])["day"]
    assert day == {"gte": START, "lte": END}
    assert [c.amount for c in found.charges] == [Decimal(2)]


def test_malformed_and_contradictory_rows_are_skipped_not_attributed() -> None:
    rows = (
        row("typed", 1, START + 5, START + 5) | {"type": "instance"},
        row("word", "abc", START + 6, START + 6),
        row("lower", 1, START + 7, START + 7) | {"currency": "usd"},
        row("good", 5, START + 8, START + 8),
    )
    found = ledger(ScriptedTransport([ok(page(*rows, count=len(rows)))]), WINDOW)
    assert [c.provider_record_id for c in found.charges] == ["good"]
    assert found.coverage is LedgerCoverage.PARTIAL


def test_a_posting_exactly_at_the_window_end_is_suppressed_on_its_own() -> None:
    edge = row("edge", 4, END, END)
    found = ledger(ScriptedTransport([ok(page(edge, count=1))]))
    assert found.charges == ()
    assert found.coverage is LedgerCoverage.UNAVAILABLE
