#!/usr/bin/env python3
# Drive the Vast report inventory's instances through the existing offline transport.
"""Instances cover absence only after a full, duplicate-free traversal."""

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_report_support import PROOF, instance, page, requests

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.report_inventory import report_inventory


def test_complete_paged_instances_keep_exact_ids_and_cover_absence() -> None:
    first = ok(page([instance(7)], 2, "next"))
    transport = ScriptedTransport([first, ok(page([instance(3)], 2))])
    source = report_inventory(scripted_client(transport), lambda _: PROOF)
    batch = source.list_instances()
    assert batch.complete is True
    assert [row.ref for row in batch.rows] == [
        ResourceId("vast", "7"),
        ResourceId("vast", "3"),
    ]
    assert requests(transport) == [("GET", "/v1/instances/")] * 2


@pytest.mark.parametrize(
    "answers",
    [
        [page([instance(1), instance(1)], 2)],
        [page([instance(1)], 3)],
        [page([instance(1)], 2, "cursor"), page([], 2, "cursor")],
    ],
)
def test_partial_or_duplicate_instances_publish_no_batch(answers: list[str]) -> None:
    transport = ScriptedTransport([ok(body) for body in answers])
    source = report_inventory(scripted_client(transport), lambda _: PROOF)
    with pytest.raises(ProviderCallError) as caught:
        source.list_instances()
    assert caught.value.failure == ProviderFailure(FailureCause.UNREADABLE_RESPONSE)
