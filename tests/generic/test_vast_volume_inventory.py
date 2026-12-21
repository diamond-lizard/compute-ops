#!/usr/bin/env python3
# Drive typed volume inventory through the existing offline transport.
"""Leave reported size, attachment state and negative recovery unproved."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive
from compute_ops.providers.base.provider_rates import RateAvailability
from compute_ops.providers.vast.volume_inventory import (
    find_volume_info,
    get_volume_info,
)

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


def test_visible_identity_does_not_infer_size_or_an_empty_attachment_set() -> None:
    transport = ScriptedTransport([ok(json.dumps({"volumes": [ROW]}))])
    result = get_volume_info(scripted_client(transport), REF)
    assert isinstance(result, ExactMatch)
    assert result.value.label == "attempt"
    assert result.value.size_gb is None
    assert result.value.storage_rate is RateAvailability.UNKNOWN
    assert result.value.attached_instances is None
    assert result.value.extras["vast"]["machine_id"] == 90


@pytest.mark.parametrize(
    "payload",
    [
        {"volumes": []},
        {"volumes": [ROW, ROW]},
        {"volumes": [ROW], "next_token": "next"},
    ],
)
def test_empty_partial_or_duplicate_inventory_cannot_confirm_outcome(
    payload: dict[str, object],
) -> None:
    transport = ScriptedTransport([ok(json.dumps(payload))])
    assert (
        get_volume_info(scripted_client(transport), REF)
        is Inconclusive.INCOMPLETE_INVENTORY
    )


def test_divergent_volume_names_never_resolve_an_exact_label() -> None:
    transport = ScriptedTransport(
        [ok(json.dumps({"volumes": [{**ROW, "volume_name": "other"}]}))]
    )
    assert (
        find_volume_info(scripted_client(transport), "attempt")
        is Inconclusive.LABELS_UNAVAILABLE
    )


def test_visible_name_is_not_yet_proof_of_recovery_uniqueness() -> None:
    transport = ScriptedTransport([ok(json.dumps({"volumes": [ROW]}))])
    assert (
        find_volume_info(scripted_client(transport), "attempt")
        is Inconclusive.INCOMPLETE_INVENTORY
    )
