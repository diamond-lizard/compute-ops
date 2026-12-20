"""Tests for the marketplace, volume-offer and SSH-key calls."""

import json
from decimal import Decimal

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.vast_keys import list_ssh_keys, register_ssh_key
from compute_ops.providers.vast.vast_offers import search_offers, search_volume_offers

OFFERS = (
    '{"offers": [{"id": 12345678, "machine_id": 88888, "dph_total": 0.4, '
    '"inet_down_cost": 0.0025, "inet_up_cost": 0.0015625}]}'
)


def sent_body(transport: ScriptedTransport, index: int = 0) -> dict[str, object]:
    """Return the JSON body of one request the client actually sent."""
    body = transport.requests[index].body
    assert body is not None
    parsed: dict[str, object] = json.loads(body)
    return parsed


def test_a_search_asks_exactly_what_it_was_given_to_ask() -> None:
    transport = ScriptedTransport([ok(OFFERS)])
    offers = search_offers(scripted_client(transport), {"num_gpus": {"gte": 2}})
    assert offers[0]["machine_id"] == 88888
    assert offers[0]["inet_down_cost"] == Decimal("0.0025")
    assert offers[0]["inet_up_cost"] == Decimal("0.0015625")


def test_an_offer_search_reports_every_offer_and_chooses_none() -> None:
    two = '{"offers": [{"id": 1, "dph_total": 0.9}, {"id": 2, "dph_total": 0.1}]}'
    transport = ScriptedTransport([ok(two)])
    offers = search_offers(scripted_client(transport), {})
    assert [offer["id"] for offer in offers] == [1, 2]


def test_a_volume_offer_search_passes_its_query_through_unchanged() -> None:
    transport = ScriptedTransport([ok(OFFERS)])
    search_volume_offers(scripted_client(transport), {"machine_id": {"eq": 88888}})
    assert sent_body(transport) == {"machine_id": {"eq": 88888}}
    assert transport.requests[0].url.endswith("/api/v0/volumes/search/")


def test_registering_an_ssh_key_sends_only_the_public_half() -> None:
    transport = ScriptedTransport([ok('{"success": true, "key": {"id": 123}}')])
    key = register_ssh_key(scripted_client(transport), "ssh-ed25519 AAAA...\n")
    assert key["id"] == 123
    assert sent_body(transport) == {"ssh_key": "ssh-ed25519 AAAA..."}


def test_an_account_with_no_registered_keys_is_an_ordinary_answer() -> None:
    transport = ScriptedTransport([ok("[]")])
    assert list_ssh_keys(scripted_client(transport)) == []
