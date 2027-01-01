#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_capacity_price_edges.py
"""Unusable volume rows are marked or rejected; no price or ID is filled in."""

import pytest
from fake_client import scripted_client
from test_vast_capacity_quotes import CAPACITY, search

from compute_ops.providers.base.provider_rates import RateAvailability
from compute_ops.providers.vast.capacity_quotes import capacity_quotes
from compute_ops.providers.vast.vast_errors import MalformedResponseError

UNPRICED = "unpublished or invalid volume price terms"


def without(field: str) -> dict[str, object]:
    return {name: value for name, value in CAPACITY.items() if name != field}


@pytest.mark.parametrize(
    ("row", "monthly_known"),
    [
        (without("storage_cost"), False),
        (without("storage_total_cost"), True),
        ({**CAPACITY, "storage_cost": -90}, False),
        ({**CAPACITY, "storage_total_cost": -1}, True),
    ],
    ids=["no monthly", "no hourly", "negative monthly", "negative hourly"],
)
def test_an_absent_or_negative_rate_is_unknown_and_ineligible(
    row: dict[str, object], *, monthly_known: bool
) -> None:
    (quote,) = capacity_quotes(scripted_client(search(row)), 8)
    assert quote.ineligible_reason == UNPRICED
    assert (quote.storage_rate is not RateAvailability.UNKNOWN) is monthly_known
    assert (quote.quoted_hourly is None) is monthly_known


@pytest.mark.parametrize("field", ["storage_cost", "storage_total_cost"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_a_non_finite_rate_makes_the_whole_search_unreadable(
    field: str, value: float
) -> None:
    transport = search({**CAPACITY, field: value}, CAPACITY)
    with pytest.raises(MalformedResponseError, match="the answer was not JSON"):
        capacity_quotes(scripted_client(transport), 8)


@pytest.mark.parametrize(
    ("row", "why"),
    [
        (without("id"), "no 'id' in the answer"),
        ({**CAPACITY, "id": None}, "'id' is not a whole number"),
        ({**CAPACITY, "id": "51"}, "'id' is not a whole number"),
        ({**CAPACITY, "id": 0}, "invalid capacity or machine identifier"),
    ],
    ids=["absent", "null", "text", "zero"],
)
def test_a_row_without_a_usable_id_is_never_given_one(
    row: dict[str, object], why: str
) -> None:
    with pytest.raises(MalformedResponseError, match=why):
        capacity_quotes(scripted_client(search(row, CAPACITY)), 8)
