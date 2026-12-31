#!/usr/bin/env python3
# Drive typed volume inventory through the existing offline transport.
"""Leave attachment state unproved; only a whole listing shows absence."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.core.deletion_port import Target
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.base.provider_rates import RateAvailability
from compute_ops.providers.vast.destroy_send import VastDeletionPort
from compute_ops.providers.vast.volume_inventory import (
    get_volume_info,
)
from compute_ops.providers.vast.volume_lookup import find_volume_info

REF = ResourceId("vast", "19")
ROW: dict[str, object] = {
    "id": 19,
    "machine_id": 90,
    "name": "attempt",
    "disk_space": 200,
    "storage_cost": 0,
    "instances": [],
    "status": "active",
}


def test_visible_identity_does_not_infer_an_empty_attachment_set() -> None:
    transport = ScriptedTransport([ok(json.dumps({"volumes": [ROW]}))])
    result = get_volume_info(scripted_client(transport), REF)
    assert isinstance(result, ExactMatch)
    assert result.value.label == "attempt"
    assert result.value.size_gb == 200
    assert result.value.storage_rate is RateAvailability.UNKNOWN
    assert result.value.attached_instances is None
    assert result.value.extras["vast"]["machine_id"] == 90


@pytest.mark.parametrize(
    ("payload", "found", "presence"),
    [
        ({"volumes": []}, CompleteNegative(), Presence.ABSENT),
        (
            {"volumes": [ROW, ROW]},
            Inconclusive.INCOMPLETE_INVENTORY,
            Presence.UNKNOWN,
        ),
        (
            {"volumes": [], "next_token": "next"},
            Inconclusive.INCOMPLETE_INVENTORY,
            Presence.UNKNOWN,
        ),
        (
            {"success": False, "volumes": []},
            Inconclusive.INCOMPLETE_INVENTORY,
            Presence.UNKNOWN,
        ),
    ],
    ids=["empty", "duplicate", "paged", "unsuccessful"],
)
def test_only_a_whole_listing_shows_a_volume_absent(
    payload: dict[str, object], found: object, presence: Presence
) -> None:
    reply = ok(json.dumps(payload))
    client = scripted_client(ScriptedTransport([reply, reply]))
    assert get_volume_info(client, REF) == found
    port = VastDeletionPort(client)
    assert port.observe(Target(REF, ResourceKind.VOLUME)) is presence


def test_divergent_volume_names_never_resolve_an_exact_label() -> None:
    transport = ScriptedTransport(
        [ok(json.dumps({"volumes": [{**ROW, "volume_name": "other"}]}))]
    )
    assert (
        find_volume_info(scripted_client(transport), "attempt")
        is Inconclusive.LABELS_UNAVAILABLE
    )


def test_a_label_matches_one_listed_volume_or_none() -> None:
    reply = ok(json.dumps({"volumes": [ROW]}))
    client = scripted_client(ScriptedTransport([reply, reply]))
    found = find_volume_info(client, "attempt")
    assert isinstance(found, ExactMatch)
    assert found.value.ref == REF
    assert find_volume_info(client, "another") == CompleteNegative()
