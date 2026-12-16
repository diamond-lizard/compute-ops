#!/usr/bin/env python3
# Check renting the named offer exactly, with its accepted terms, with make pytest.
"""Tests for renting exactly the offer the operator named."""

import json
from typing import TYPE_CHECKING

from fake_access import EchoTransport, access_in
from fake_client import scripted_client
from fake_rental import (
    CAPACITY,
    CREATED,
    INSTANCE,
    LISTED,
    MADE,
    MADE_VOLUME_ID,
    offer_answer,
    request,
    terms,
)
from fake_transport import ScriptedTransport, ok
from state_fixtures import viewed

from vast_engine.confirmation import Confirmation
from vast_engine.identity import ResourceId
from vast_engine.rent import rent_named_offer
from vast_engine.state.term_reads import accepted_terms
from vast_engine.volume_plan import VolumeIntent, VolumePlan

if TYPE_CHECKING:
    from pathlib import Path

NONE_LISTED = '{"instances": [], "next_token": null}'


def test_the_offer_named_is_the_offer_accepted(tmp_path: Path) -> None:
    access, bound, _ = access_in(tmp_path)
    transport = ScriptedTransport([ok(offer_answer()), ok(offer_answer()), ok(CREATED)])
    rented = rent_named_offer(
        scripted_client(transport),
        access,
        request(),
        Confirmation(given_in_advance=True),
    )
    assert rented.target.identity == ResourceId("vast", "4242")
    assert transport.requests[2].url.endswith("/api/v0/asks/77/")
    with viewed(bound.root) as db:
        assert accepted_terms(db, rented) == INSTANCE


def test_the_volume_a_rental_attaches_is_named_in_the_request(tmp_path: Path) -> None:
    access, _, _ = access_in(tmp_path)
    transport = EchoTransport(
        [
            ok(offer_answer()),
            ok(CAPACITY),
            ok(offer_answer()),
            ok(CAPACITY),
            ok(MADE),
            ok(LISTED),
            ok(offer_answer()),
            ok(CREATED),
        ]
    )
    rent_named_offer(
        scripted_client(transport),
        access,
        request(
            volume_plan=VolumePlan(VolumeIntent.CREATE_VOLUME),
            mount_path="/volume",
            terms=terms(volume=True),
        ),
        Confirmation(given_in_advance=True),
    )
    sent = json.loads(transport.requests[-1].body or b"{}")
    assert sent["volume_info"] == {
        "create_new": False,
        "volume_id": MADE_VOLUME_ID,
        "mount_path": "/volume",
    }
    assert "template_hash_id" not in sent
