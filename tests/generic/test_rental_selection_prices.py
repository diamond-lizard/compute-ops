#!/usr/bin/env python3
# Check quotes become exact terms and real changes are caught, with make pytest.
"""Zero is a price; unknown, mixed or changed terms never reach acceptance."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from rental_selection_support import offer, rate
from rental_selection_terms_support import ASK, held, refusal, terms_of

from compute_ops.core.rental_selection_prices import live_quote
from compute_ops.core.rental_selection_types import Refusal
from compute_ops.core.state.terms import Applicability
from compute_ops.providers.base.provider_rates import BandwidthRates, RateAvailability

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_quotes import Quote

type Names = frozenset[str]
NA = RateAvailability.NOT_APPLICABLE
FREE = BandwidthRates(inbound=rate("0", "GB"), outbound=rate("0", "GB"))
UNKNOWN = BandwidthRates(inbound=rate("0.01", "GB"), outbound=RateAvailability.UNKNOWN)
TERABYTE = BandwidthRates(inbound=rate("0.01", "TB"), outbound=NA)
SPEC = {"machine_id": 20, "disk_space": Decimal(500)}
NONE: Names = frozenset()


def refused(live: Quote, was: Quote | None = None, ok: Names = NONE) -> Refusal:
    before = None if was is None else held(was)
    return refusal(lambda: live_quote(lambda _h, _n: live, ASK, before, ok))


def test_zero_rates_are_valid_prices_and_keep_their_units() -> None:
    found = terms_of(offer(hourly_price=rate("0", "hour"), bandwidth=FREE))
    assert (found.hourly_rate, found.inbound.rate) == (Decimal(0), Decimal(0))
    assert found.inbound.unit == "GB"


def test_not_applicable_is_exempt_but_unknown_is_refused() -> None:
    assert terms_of(offer()).outbound.mode is Applicability.NOT_APPLICABLE
    assert refused(offer(bandwidth=UNKNOWN)) is Refusal.QUOTE


@pytest.mark.parametrize(
    "changes",
    [
        {"interruptible": True},
        {"gpu_count": 0},
        {"vram_per_gpu_gb": 8.0},
        {"ineligible_reason": "insufficient host disk"},
        {"hourly_price": RateAvailability.UNKNOWN},
        {"hourly_price": rate("0.4", "month")},
        {"hourly_price": rate("0.4", "hour", "EUR")},
        {"handle": "78"},
    ],
)
def test_unsuitable_quotes_are_refused(changes: dict[str, object]) -> None:
    assert refused(offer(**changes)) is Refusal.QUOTE


@pytest.mark.parametrize(
    "changes",
    [
        {"hourly_price": rate("0.5", "hour")},
        {"bandwidth": TERABYTE},
        {"extras": {"vast": {**SPEC, "machine_id": 21}}},
        {"extras": {"vast": {"machine_id": 20}}},
    ],
)
def test_changed_terms_veto_an_accepted_quote(changes: dict[str, object]) -> None:
    accepted = offer(extras={"vast": SPEC})
    live = offer(**{"extras": {"vast": SPEC}, **changes})
    assert refused(live, accepted) is Refusal.CHANGED


def test_an_absent_field_differs_from_an_explicit_none() -> None:
    accepted = offer(extras={"vast": {**SPEC, "location": None}})
    assert refused(offer(extras={"vast": SPEC}), accepted) is Refusal.CHANGED


def test_only_declared_provider_extras_are_cosmetic() -> None:
    accepted = offer(extras={"vast": {**SPEC, "reliability": 0.9}})
    shifted = offer(extras={"vast": {**SPEC, "reliability": 0.5}})
    assert refused(shifted, accepted) is Refusal.CHANGED
    cosmetic = frozenset({"vast.reliability"})
    live_quote(lambda _h, _n: shifted, ASK, held(accepted), cosmetic)
    pricier = replace(shifted, hourly_price=rate("0.9", "hour"))
    assert refused(pricier, accepted, frozenset({"hourly_price"})) is Refusal.CHANGED


def test_prepared_evidence_is_a_snapshot_of_the_provider_mapping() -> None:
    details = {"machine_id": 20}
    moved = offer(extras={"vast": details})
    seen, _ = live_quote(lambda _h, _n: moved, ASK, None, NONE)
    details["machine_id"] = 99
    assert seen.extras["vast"]["machine_id"] == 20
