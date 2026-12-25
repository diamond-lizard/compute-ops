"""Tests for reading vast.ai's own ledger of bandwidth charges."""

import json
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.vast_charges import BandwidthCharges, bandwidth_charges

CONTRACT = 9
SINCE, UNTIL = 1_787_000_000, 1_787_007_200


def page(rows: list[str], token: str | None, total: int | None = None) -> str:
    """Return one charges page; its total is its own rows unless more follow."""
    listed = ", ".join(rows)
    ending = f'"next_token": "{token}"' if token else '"next_token": null'
    count = len(rows) if total is None else total
    return f'{{"results": [{listed}], "total": {count}, {ending}}}'


def source_row(source: str, amounts: dict[str, float]) -> str:
    """Return one charge row whose items carry the named dollar amounts."""
    items = ", ".join(
        f'{{"type": {json.dumps(kind)}, "amount": {amount}}}'
        for kind, amount in amounts.items()
    )
    return f'{{"source": {json.dumps(source)}, "items": [{items}]}}'


def query_of(transport: ScriptedTransport, index: int) -> dict[str, str]:
    """Return the decoded query string the indexed request actually sent."""
    parsed = parse_qs(urlsplit(transport.requests[index].url).query)
    return {name: values[0] for name, values in parsed.items()}


def test_one_page_sums_both_directions_for_its_contract() -> None:
    rows = [
        source_row("instance-9", {"bwd": 0.512, "bwu": 0.128}),
        source_row("volume-42", {"bwd": 99.0}),
    ]
    transport = ScriptedTransport([ok(page(rows, None))])
    charges = bandwidth_charges(scripted_client(transport), CONTRACT, SINCE, UNTIL)
    assert charges == BandwidthCharges(
        down_dollars=Decimal("0.512"), up_dollars=Decimal("0.128")
    )


def test_the_window_and_type_travel_inside_the_filters() -> None:
    transport = ScriptedTransport([ok(page([], None))])
    bandwidth_charges(scripted_client(transport), CONTRACT, SINCE, UNTIL)
    sent = json.loads(query_of(transport, 0)["select_filters"])
    assert sent == {
        "day": {"gte": SINCE, "lte": UNTIL},
        "type": {"in": ["instance"]},
    }
    assert query_of(transport, 0)["limit"] == "500"


def test_a_second_page_is_followed_until_the_cursor_runs_out() -> None:
    first = page([source_row("instance-9", {"bwd": 0.25})], "more", 2)
    second = page([source_row("instance-9", {"bwu": 0.75})], None, 2)
    transport = ScriptedTransport([ok(first), ok(second)])
    charges = bandwidth_charges(scripted_client(transport), CONTRACT, SINCE, UNTIL)
    assert charges == BandwidthCharges(
        down_dollars=Decimal("0.25"), up_dollars=Decimal("0.75")
    )
    assert len(transport.requests) == 2
    assert query_of(transport, 1)["after_token"] == "more"


def test_another_contract_rows_change_nothing_here() -> None:
    stranger = page([source_row("instance-8", {"bwd": 40.0})], None)
    transport = ScriptedTransport([ok(stranger)])
    charges = bandwidth_charges(scripted_client(transport), CONTRACT, SINCE, UNTIL)
    assert charges == BandwidthCharges(down_dollars=None, up_dollars=None)


def test_a_matched_row_without_bandwidth_entries_lists_neither_direction() -> None:
    row = source_row("instance-9", {"gpu": 4.0, "disk": 2.0})
    transport = ScriptedTransport([ok(page([row], None))])
    charges = bandwidth_charges(scripted_client(transport), CONTRACT, SINCE, UNTIL)
    assert charges == BandwidthCharges(down_dollars=None, up_dollars=None)
