#!/usr/bin/env python3
# Exercise whole-day attribution of Vast charges offline.
"""A Vast row's days are all counted, even where the window starts mid-day."""

import json
from datetime import timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest
from fake_transport import ScriptedTransport, ok
from vast_ledger_fixtures import (
    CLOSES,
    DAY,
    DAYS,
    END,
    FIRST,
    OPENS,
    START,
    ledger,
    page,
)

from compute_ops.providers.base.provider_ledger import LedgerCoverage


def row(start: int, end: int, **changed: object) -> dict[str, object]:
    """Derive a matching volume posting over the named days."""
    return {**FIRST, "amount": 0.153, "start": start, "end": end, **changed}


@pytest.mark.parametrize(
    ("start", "end", "first", "after"),
    [
        (START, END, OPENS, CLOSES + timedelta(days=1)),
        (START, START, OPENS, CLOSES),
        (END, END, CLOSES, CLOSES + timedelta(days=1)),
    ],
    ids=["first-day-and-later", "first-day-only", "report-day"],
)
def test_a_row_of_any_queried_day_is_counted_over_its_whole_days(
    start: int, end: int, first: object, after: object
) -> None:
    transport = ScriptedTransport([ok(page(row(start, end), count=1))])
    found = ledger(transport)
    assert [(c.amount, c.currency, c.start, c.end) for c in found.charges] == [
        (Decimal("0.153"), "USD", first, after)
    ]
    assert (found.coverage, found.none_listed) == (LedgerCoverage.PARTIAL, False)
    assert (found.covered, found.counted) == (DAYS, DAYS)
    query = parse_qs(urlsplit(transport.requests[0].url).query)
    assert json.loads(query["select_filters"][0])["day"] == {"gte": START, "lte": END}


def test_a_stated_currency_is_kept() -> None:
    found = ledger(
        ScriptedTransport([ok(page(row(START, START, currency="EUR"), count=1))])
    )
    assert [c.currency for c in found.charges] == ["EUR"]


@pytest.mark.parametrize(
    "bad",
    [
        row(START + 1, END),
        row(START, END + 1),
        row(END, START),
        row(START - DAY, START),
        row(START, START, type="instance"),
        row(START, START, amount="abc"),
        row(START, START, currency="usd"),
    ],
    ids=[
        "start-within-day",
        "end-within-day",
        "reversed",
        "before-the-days",
        "kind",
        "amount",
        "currency",
    ],
)
def test_an_unverified_row_is_withheld_and_the_others_are_kept(
    bad: dict[str, object],
) -> None:
    good = row(END, END, amount=5)
    found = ledger(ScriptedTransport([ok(page(bad, good, count=2))]))
    assert [c.amount for c in found.charges] == [Decimal(5)]
    assert found.coverage is LedgerCoverage.PARTIAL


def test_an_incomplete_read_keeps_its_rows_and_claims_no_coverage() -> None:
    first = page(row(START, START), count=2, cursor="next")
    found = ledger(ScriptedTransport([ok(first), ok(page(count=2))]))
    assert [c.amount for c in found.charges] == [Decimal("0.153")]
    assert (found.covered, found.counted) == (None, DAYS)
