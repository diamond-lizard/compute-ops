#!/usr/bin/env python3
# Exercise exact billing scope, page coverage and parent attribution offline.
"""A Vast billing page never promotes unverified settlement to actual zero."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage
from compute_ops.providers.vast.charge_ledger import read_contract_charges

REF = ResourceId("vast", "19")
START, END = 1_790_000_000, 1_790_086_400
FIRST: dict[str, object] = {
    "id": "first",
    "source": "volume-19",
    "type": "volume",
    "currency": "USD",
    "amount": 0,
    "start": START,
    "end": START,
    "items": [{"type": "gpu", "amount": 40}],
}


def page(*rows: dict[str, object], count: int, cursor: str | None = None) -> str:
    """Encode a counted billing page for the injected transport."""
    return json.dumps({"results": rows, "total": count, "next_token": cursor})


def ledger(transport: ScriptedTransport) -> ChargeLedger:
    """Read one fixed volume window; same-number instances are distinct."""
    return read_contract_charges(
        scripted_client(transport),
        REF,
        ResourceKind.VOLUME,
        start=datetime.fromtimestamp(START, UTC),
        end=datetime.fromtimestamp(END, UTC),
    )


def test_exact_parent_zero_and_window_survive_pagination_without_double_counting() -> (
    None
):
    first = page(
        FIRST, {**FIRST, "source": "instance-19", "amount": 99}, count=4, cursor="next"
    )
    second = page(
        FIRST, {**FIRST, "id": "second", "amount": 2, "start": END, "end": END}, count=4
    )
    transport = ScriptedTransport([ok(first), ok(second)])
    found = ledger(transport)
    assert found.coverage is LedgerCoverage.PARTIAL
    assert [charge.amount for charge in found.charges] == [Decimal(0), Decimal(2)]
    assert all(
        charge.ref == REF and charge.kind is ResourceKind.VOLUME
        for charge in found.charges
    )
    queries = [parse_qs(urlsplit(req.url).query) for req in transport.requests]
    assert [json.loads(query["select_filters"][0]) for query in queries] == [
        {"day": {"gte": START, "lte": END}, "type": {"in": ["volume"]}},
    ] * 2
    assert queries[1]["after_token"] == ["next"]
    assert all(query["format"] == ["table"] for query in queries)


@pytest.mark.parametrize(
    "last", [page(count=3), page(FIRST, count=3, cursor="next"), page(FIRST, count=2)]
)
def test_incomplete_or_repeated_page_preserves_the_observed_prefix(last: str) -> None:
    transport = ScriptedTransport([ok(page(FIRST, count=3, cursor="next")), ok(last)])
    found = ledger(transport)
    assert found.coverage is LedgerCoverage.PARTIAL
    assert [charge.amount for charge in found.charges] == [Decimal(0)]
    assert found.detail == "charge pagination was incomplete or contradictory"


def test_empty_and_denied_ledgers_do_not_report_successful_zero() -> None:
    empty = ledger(ScriptedTransport([ok(page(count=0))]))
    assert empty.coverage is LedgerCoverage.UNAVAILABLE
    failed = ledger(ScriptedTransport([refused(403, "forbidden", "read denied")]))
    assert failed.coverage is LedgerCoverage.FAILED


def test_conflicting_postings_and_missing_currency_are_not_attributed() -> None:
    raw = page(FIRST, {**FIRST, "amount": 10}, {**FIRST, "currency": None}, count=3)
    found = ledger(ScriptedTransport([ok(raw)]))
    assert found.coverage is LedgerCoverage.UNAVAILABLE
    assert found.charges == ()
