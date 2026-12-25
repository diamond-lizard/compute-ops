#!/usr/bin/env python3
# Check how listed bandwidth totals are worded with make pytest.
"""Zero is printed only for a listed zero total, never for a small amount."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from fake_transport import ScriptedTransport, ok
from preview_charge_support import STARTED, shown_detail

from compute_ops.providers.vast.instance_preview_costs import detail
from compute_ops.providers.vast.vast_charges import BandwidthCharges

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def _clause(down: str | None, up: str | None) -> str:
    charges = BandwidthCharges(
        None if down is None else Decimal(down), None if up is None else Decimal(up)
    )
    return detail({}, None, 0.0, charges)


@pytest.mark.parametrize(
    ("amount", "shown"),
    [
        ("0", "$0.00"),
        ("0.0", "$0.00"),
        ("0.004", "less than $0.01"),
        ("0.005", "less than $0.01"),
        ("0.006", "$0.01"),
        ("-0.004", "a credit under $0.01"),
        ("-0.005", "a credit under $0.01"),
        ("-0.006", "$-0.01"),
    ],
)
def test_an_amount_is_never_rounded_to_zero(amount: str, shown: str) -> None:
    text = _clause(amount, amount)
    assert f"; vast.ai has billed {shown} downloading and {shown} uploading " in text
    assert "$-0.00" not in text


@pytest.mark.parametrize(
    ("down", "up", "clause"),
    [
        ("0", None, "$0.00 downloading so far; uploading: none shown yet; "),
        (None, "0", "$0.00 uploading so far; downloading: none shown yet; "),
        (None, "0.13", "$0.13 uploading so far; downloading: none shown yet; "),
    ],
    ids=["zero-down", "zero-up", "up-only"],
)
def test_an_unlisted_direction_is_not_given_an_amount(
    down: str | None, up: str | None, clause: str
) -> None:
    assert f"; vast.ai has billed {clause}" in _clause(down, up)


def test_a_billed_half_cent_is_shown_rounded_up(installed_site: Site) -> None:
    instance(installed_site)
    row = '{"source": "instance-9", "items": [{"type": "bwd", "amount": 2.675}]}'
    billed = ok(f'{{"results": [{row}], "total": 1, "next_token": null}}')
    text = shown_detail(installed_site, ScriptedTransport([STARTED, billed]))
    assert (
        "; vast.ai has billed $2.68 downloading so far; uploading: none shown yet; "
        in text
    )
    assert "$0.00" not in text


def test_listed_amounts_which_cancel_out_are_a_zero_total() -> None:
    total = Decimal("0.5") + Decimal("-0.5")
    text = _clause(str(total), None)
    assert "; vast.ai has billed $0.00 downloading so far; " in text
