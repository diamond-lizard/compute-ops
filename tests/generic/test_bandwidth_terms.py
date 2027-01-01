#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_bandwidth_terms.py
"""The preview names each direction's unit; a missing rate lets nothing be made."""

from typing import TYPE_CHECKING

import pytest
from rental_selection_market_support import Market, selection_ports
from rental_selection_state_support import installed
from rental_selection_support import offer, rate
from rental_selection_terms_support import ASK
from vast_rental_wire_support import OFFER
from vast_volume_create_support import FRESH, rig_of, sent

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_summary import describe
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.providers.base.provider_rates import BandwidthRates, RateAvailability

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.providers.base.provider_rates import ObservedRate

NA = RateAvailability.NOT_APPLICABLE
SIDES = {
    "inbound": ("inet_down_cost",),
    "outbound": ("inet_up_cost",),
    "both": ("inet_down_cost", "inet_up_cost"),
}
ASKS = {"no volume": ASK, "new volume": FRESH}


@pytest.mark.parametrize(
    ("inbound", "outbound", "lines"),
    [
        (rate("0.01", "GB"), rate("0.02", "GB"), ("0.01 USD/GB", "0.02 USD/GB")),
        (rate("0", "GB"), NA, ("0 USD/GB", "not applicable")),
        (rate("0.5", "TB"), rate("0", "GB"), ("0.5 USD/TB", "0 USD/GB")),
    ],
)
def test_the_preview_gives_each_direction_its_unit(
    tmp_path: Path,
    inbound: ObservedRate,
    outbound: ObservedRate,
    lines: tuple[str, str],
) -> None:
    access, _ = installed(tmp_path)
    priced = BandwidthRates(inbound=inbound, outbound=outbound)
    ports = selection_ports(Market(quote=offer(bandwidth=priced)))
    shown = describe(select_rental(access, ports, ASK))
    found = [line for line in shown if line.startswith("Bandwidth")]
    assert found == [f"Bandwidth in: {lines[0]}", f"Bandwidth out: {lines[1]}"]


def unpriced(fields: tuple[str, ...], how: str) -> dict[str, object]:
    row = {name: value for name, value in OFFER.items() if name not in fields}
    return row | dict.fromkeys(fields) if how == "null" else row


@pytest.mark.parametrize("how", ["null", "absent"])
@pytest.mark.parametrize("named", ASKS.values(), ids=ASKS)
@pytest.mark.parametrize("fields", SIDES.values(), ids=SIDES)
def test_advance_consent_creates_nothing_without_bandwidth_terms(
    tmp_path: Path, fields: tuple[str, ...], named: RentalSelection, how: str
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.offers = [unpriced(fields, how)]
    with pytest.raises(SelectionError) as caught:
        rig.rent(named)
    assert caught.value.reason is Refusal.QUOTE
    assert str(caught.value) == (
        "instance offer is ineligible: unpublished or invalid price terms"
    )
    assert sent(wire) == []


@pytest.mark.parametrize("how", ["null", "absent"])
@pytest.mark.parametrize("fields", SIDES.values(), ids=SIDES)
def test_terms_lost_after_confirmation_create_neither_volume_nor_instance(
    tmp_path: Path, fields: tuple[str, ...], how: str
) -> None:
    rig, wire = rig_of(tmp_path)
    moved = [unpriced(fields, how)]
    result = rig.rent(FRESH, change=lambda _: setattr(wire, "offers", moved))
    names = ["bandwidth", "ineligible_reason", *(f"vast.{f}" for f in fields)]
    assert result.status is Status.STALE
    assert f"instance offer changed ({', '.join(names)})" in result.detail
    assert sent(wire) == []
