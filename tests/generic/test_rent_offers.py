#!/usr/bin/env python3
# Check renting the named offer exactly, with its accepted terms, with make pytest.
"""Tests for renting exactly the offer the operator named."""

import json
from typing import TYPE_CHECKING

from fake_access import EchoTransport, reopened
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

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.rent import rent_named_offer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

NONE_LISTED = '{"instances": [], "next_token": null}'


def test_the_offer_named_is_the_offer_accepted(installed_bound: Bound) -> None:
    bound = installed_bound
    access = reopened(bound)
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


def test_the_volume_a_rental_attaches_is_named_in_the_request(
    installed_bound: Bound,
) -> None:
    access = reopened(installed_bound)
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
