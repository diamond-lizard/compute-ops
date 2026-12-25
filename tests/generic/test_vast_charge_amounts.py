"""Tests for how exactly billed bandwidth amounts are read from the ledger."""

from decimal import Decimal

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.vast_charges import BandwidthCharges, bandwidth_charges
from compute_ops.providers.vast.vast_errors import MalformedResponseError


def page(item: str, token: str, total: int = 1) -> str:
    """Return one charges page whose single row holds the given item."""
    row = f'{{"source": "instance-9", "items": [{item}]}}'
    return f'{{"results": [{row}], "total": {total}, "next_token": {token}}}'


def test_amounts_on_separate_pages_add_up_exactly() -> None:
    first = page('{"type": "bwd", "amount": 0.1}', '"more"', 2)
    second = page('{"type": "bwd", "amount": 0.2}', "null", 2)
    transport = ScriptedTransport([ok(first), ok(second)])
    charges = bandwidth_charges(scripted_client(transport), 9, 0, 1)
    assert charges == BandwidthCharges(Decimal("0.3"), None)


@pytest.mark.parametrize(
    ("items", "down", "up"),
    [
        ('{"type": "bwd", "amount": 0}', "0", None),
        ('{"type": "bwu", "amount": 0}', None, "0"),
        ('{"type": "bwd", "amount": 0}, {"type": "bwu", "amount": 0}', "0", "0"),
        ('{"type": "bwd", "amount": 1.5}', "1.5", None),
        ('{"type": "bwu", "amount": 1.5}', None, "1.5"),
    ],
    ids=["zero-down", "zero-up", "zero-both", "down-only", "up-only"],
)
def test_only_a_listed_direction_has_an_amount(
    items: str, down: str | None, up: str | None
) -> None:
    transport = ScriptedTransport([ok(page(items, "null"))])
    charges = bandwidth_charges(scripted_client(transport), 9, 0, 1)
    assert charges == BandwidthCharges(
        None if down is None else Decimal(down), None if up is None else Decimal(up)
    )


def test_no_row_at_all_lists_neither_direction() -> None:
    empty = '{"results": [], "total": 0, "next_token": null}'
    transport = ScriptedTransport([ok(empty)])
    charges = bandwidth_charges(scripted_client(transport), 9, 0, 1)
    assert charges == BandwidthCharges(None, None)


@pytest.mark.parametrize(
    "amount",
    ["", ', "amount": null', ', "amount": true', ', "amount": "1.0"'],
    ids=["missing", "null", "boolean", "string"],
)
def test_an_item_without_a_numeric_amount_is_refused(amount: str) -> None:
    item = f'{{"type": "bwd"{amount}}}'
    transport = ScriptedTransport([ok(page(item, "null"))])
    with pytest.raises(
        MalformedResponseError, match="a 'bwd' item carries no numeric amount"
    ):
        bandwidth_charges(scripted_client(transport), 9, 0, 1)
