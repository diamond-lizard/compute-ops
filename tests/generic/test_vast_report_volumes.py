#!/usr/bin/env python3
# Drive the Vast report inventory's volumes through the existing offline transport.
"""Volume rows are positive evidence; no listing ever covers absence."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_report_support import PROOF, instance, page, requests

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.report_inventory import report_inventory

VOLUME: dict[str, object] = {"id": 19, "machine_id": 90, "name": "data"}


def test_visible_volumes_are_positive_evidence_and_never_complete() -> None:
    row = {**VOLUME, "instances": []}
    user = {**instance(5), "volume_info": [{"id": 19}]}
    transport = ScriptedTransport(
        [ok(json.dumps({"volumes": [row]})), ok(page([user], 1))]
    )
    source = report_inventory(scripted_client(transport), lambda _: PROOF)
    assert source.list_volumes is not None
    batch = source.list_volumes()
    assert [row.ref for row in batch.rows] == [ResourceId("vast", "19")]
    assert batch.rows[0].attached_instances == (ResourceId("vast", "5"),)
    assert batch.complete is False
    assert requests(transport) == [("GET", "/v0/volumes/"), ("GET", "/v1/instances/")]


def test_empty_volume_listing_is_not_absence_coverage() -> None:
    transport = ScriptedTransport([ok(json.dumps({"volumes": []}))])
    source = report_inventory(scripted_client(transport), lambda _: PROOF)
    assert source.list_volumes is not None
    batch = source.list_volumes()
    assert (batch.rows, batch.complete) == ((), False)


@pytest.mark.parametrize(
    "payload",
    [{"volumes": [VOLUME, VOLUME]}, {"volumes": [VOLUME], "next_token": "more"}],
)
def test_duplicate_or_paged_volumes_publish_no_batch(
    payload: dict[str, object],
) -> None:
    transport = ScriptedTransport([ok(json.dumps(payload))])
    source = report_inventory(scripted_client(transport), lambda _: PROOF)
    assert source.list_volumes is not None
    with pytest.raises(ProviderCallError) as caught:
        source.list_volumes()
    assert caught.value.failure == ProviderFailure(FailureCause.UNREADABLE_RESPONSE)
