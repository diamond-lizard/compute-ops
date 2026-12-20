#!/usr/bin/env python3
# Check a fresh volume's rental is refused when capacity terms differ.
"""A changed volume rate stops the rental before the volume is created."""

import json
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from fake_rental import CAPACITY, INSTANCE, SETTINGS, offer_answer, room_answer
from fake_transport import ok
from refusal_support import refused

from compute_ops.core.state.terms import Quote, VolumeTerms
from compute_ops.providers.vast.rent_terms import RentalTerms
from compute_ops.providers.vast.volume_rates import (
    VolumeQuoteInconsistentError,
    VolumeRateChangedError,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("changed", "what"),
    [
        ({"storage_cost": 0.06}, "monthly unit rate"),
        ({"storage_total_cost": 0.009}, "hourly equivalent"),
    ],
)
def test_capacity_whose_rate_changed_is_refused_before_the_prompt(
    tmp_path: Path, changed: dict[str, float], what: str
) -> None:
    answers = [ok(offer_answer()), ok(room_answer(**changed))]
    transport, clean = refused(
        tmp_path, answers, VolumeRateChangedError, what, volume=True
    )
    assert [item.method for item in transport.requests] == ["POST", "POST"]
    assert clean


def test_a_rate_changed_after_consent_is_refused_before_the_volume_create(
    tmp_path: Path,
) -> None:
    changed = ok(room_answer(storage_cost=0.06))
    answers = [ok(offer_answer()), ok(CAPACITY), ok(offer_answer()), changed]
    transport, clean = refused(
        tmp_path, answers, VolumeRateChangedError, "monthly unit rate", volume=True
    )
    assert [item.method for item in transport.requests] == ["POST"] * 4
    assert clean
    for sent in (transport.requests[1], transport.requests[3]):
        assert json.loads(sent.body or b"{}")["allocated_storage"] == 128


def test_a_quote_whose_two_rates_contradict_for_the_size_is_refused(
    tmp_path: Path,
) -> None:
    volume = Quote("333", "USD", VolumeTerms(128, Decimal("0.05"), Decimal("0.001")))
    room = room_answer(storage_cost=0.05, storage_total_cost=0.001)
    transport, clean = refused(
        tmp_path,
        [ok(offer_answer()), ok(room)],
        VolumeQuoteInconsistentError,
        "disagree",
        terms=RentalTerms(INSTANCE, volume, SETTINGS),
        volume=True,
    )
    assert len(transport.requests) == 2
    assert clean
