"""Tests for looking one named offer up again before renting it."""

import json
from decimal import Decimal

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.offer_lookup import look_up_offer
from compute_ops.providers.vast.offer_query import Requirement
from compute_ops.providers.vast.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
    check_offer,
)

WANTED = 47550181


def answer(*offers: dict[str, object]) -> str:
    """Return a search answer holding the given offers."""
    return json.dumps({"offers": list(offers)})


def offer(**changes: object) -> dict[str, object]:
    """Return one offer as vast.ai reports it, with any fields changed."""
    return {
        "id": WANTED,
        "ask_contract_id": WANTED,
        "machine_id": 55447,
        "num_gpus": 1,
        "gpu_ram": 32768,
        "dph_total": 0.049,
        "is_bid": False,
    } | changes


def test_an_offer_is_asked_for_by_the_field_vast_ai_actually_matches() -> None:
    transport = ScriptedTransport([ok(answer(offer()))])
    found = look_up_offer(scripted_client(transport), WANTED, 64)
    assert found.offer_id == WANTED
    body = transport.requests[0].body
    assert body is not None
    asked = json.loads(body)
    assert asked["ask_contract_id"] == {"eq": WANTED}
    assert asked["allocated_storage"] == 64


def test_the_lookup_quotes_the_same_disk_the_search_did() -> None:
    transport = ScriptedTransport([ok(answer(offer(dph_total=0.1496)))])
    found = look_up_offer(scripted_client(transport), WANTED, 64)
    assert found.price_per_hour == Decimal("0.1496")


def test_an_answer_about_some_other_offer_is_not_taken_for_this_one() -> None:
    transport = ScriptedTransport([ok(answer(offer(id=999, ask_contract_id=999)))])
    with pytest.raises(OfferGoneError):
        look_up_offer(scripted_client(transport), WANTED, 64)


def test_an_offer_that_has_gone_is_reported_as_gone() -> None:
    transport = ScriptedTransport([ok('{"offers": []}')])
    with pytest.raises(OfferGoneError, match="no longer available"):
        look_up_offer(scripted_client(transport), WANTED, 64)


def test_an_interruptible_offer_can_still_be_found_so_it_can_be_refused() -> None:
    transport = ScriptedTransport([ok(answer(offer(is_bid=True)))])
    found = look_up_offer(scripted_client(transport), WANTED, 64)
    assert found.interruptible
    with pytest.raises(OfferUnsuitableError, match="interruptible"):
        check_offer(found, Requirement(1, 12.0, 64))
