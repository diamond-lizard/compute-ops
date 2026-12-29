#!/usr/bin/env python3
# Refuse whole rentals over changed or unpublished bandwidth prices, make pytest.
"""The offer changes on the scripted wire; nothing is sent in any case."""

from typing import TYPE_CHECKING

import pytest
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import OFFER

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError

if TYPE_CHECKING:
    from pathlib import Path

SIDES = ("inet_down_cost", "inet_up_cost")


def priced(field: str, how: str) -> dict[str, object]:
    """Return the offer with one price changed, null or left out."""
    offer = dict(OFFER)
    if how == "absent":
        del offer[field]
    else:
        offer[field] = None if how == "null" else 0.02
    return offer


@pytest.mark.parametrize("how", ["changed", "null", "absent"])
@pytest.mark.parametrize("field", SIDES)
def test_a_price_moved_after_consent_rents_nothing(
    tmp_path: Path, field: str, how: str
) -> None:
    rig, asked = Rig(tmp_path), list[Rig]()

    def consented(seen: Rig) -> None:
        asked.append(seen)
        seen.wire.offers = [priced(field, how)]

    result = rig.rent(change=consented)
    names = ["bandwidth", f"vast.{field}"]
    if how != "changed":
        names.insert(1, "ineligible_reason")
    assert result.status is Status.STALE
    assert f"instance offer changed ({', '.join(names)})" in result.detail
    assert len(asked) == 1
    assert rig.wire.sent("PUT") == []


@pytest.mark.parametrize("how", ["null", "absent"])
@pytest.mark.parametrize("field", SIDES)
def test_an_unpublished_price_is_refused_before_consent(
    tmp_path: Path, field: str, how: str
) -> None:
    rig, asked = Rig(tmp_path), list[Rig]()
    rig.wire.offers = [priced(field, how)]
    with pytest.raises(SelectionError) as caught:
        rig.rent(change=asked.append)
    assert caught.value.reason is Refusal.QUOTE
    assert str(caught.value) == (
        "instance offer is ineligible: unpublished or invalid price terms"
    )
    assert asked == []
    assert rig.wire.sent("PUT") == []
