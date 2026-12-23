#!/usr/bin/env python3
# Check untrustworthy bandwidth ledgers in destruction previews with make pytest.
"""A ledger that cannot be attributed whole gives no total, not a partial one."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from fake_transport import ScriptedTransport, ok
from preview_charge_support import (
    MARKER,
    ROW,
    STARTED,
    shown_detail,
    unavailable,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def _page(*rows: str, total: int, cursor: str = "null") -> str:
    listed = ", ".join(rows)
    return f'{{"results": [{listed}], "total": {total}, "next_token": {cursor}}}'


def _billed(items: str) -> str:
    return f'{{"source": "instance-9", "items": [{items}]}}'


def _amount(amount: str) -> str:
    return _page(ROW, _billed(f'{{"type": "bwd", "amount": {amount}}}'), total=2)


@pytest.mark.parametrize(
    "pages",
    [
        [f'{{"results": "{MARKER}", "total": 0, "next_token": null}}'],
        [_page(ROW, '{"items": []}', total=2)],
        [_page(ROW, _billed('{"amount": 0.5}'), total=2)],
        [_page(ROW, _billed(f'"{MARKER}"'), total=2)],
        [_amount("1e1000000")],
        [_amount("1e999999")],
        [_page(ROW, total=2)],
        [_page(ROW, total=3, cursor='"again"')] * 2,
        [f'{{"results": [{ROW}], "total": 1}}'],
    ],
    ids=[
        "malformed",
        "missing-source",
        "untyped-item",
        "non-mapping-item",
        "overflowing-amount",
        "enormous-amount",
        "short-of-total",
        "repeated-cursor",
        "missing-cursor",
    ],
)
def test_an_untrustworthy_ledger_is_said_to_be_unreadable(
    pages: list[str], installed_site: Site
) -> None:
    instance(installed_site)
    transport = ScriptedTransport([STARTED, *map(ok, pages)])
    detail = shown_detail(installed_site, transport)
    assert unavailable("unreadable response") in detail
    assert "has billed" not in detail
    assert "$0.51" not in detail
    assert MARKER not in detail
    assert transport.answers == []
