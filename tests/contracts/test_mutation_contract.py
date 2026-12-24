#!/usr/bin/env python3
# Compare creation receipts and later recovery across two offline backends.
"""Neither an ambiguous refusal nor a lost response authorizes a replay."""

import json
from dataclasses import replace

import pytest
from fake_client import scripted_client
from mutation_cases import FakeCreation, Reply, vast_creation

from compute_ops.core.instance_shape import build_instance_shape
from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    is_retryable,
)
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.base.provider_quotes import CreateRequest
from compute_ops.providers.vast.instance_inventory import find_instance_info
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import create_instance

_REQUEST = CreateRequest(
    handle="gpu_offer:east", disk_gb=64, image="image", attempt_label="tool_xyz"
)


def _fake_outcome(reply: Reply) -> ResourceId | ProviderFailure:
    fake = FakeCreation(reply, [], {})
    try:
        result: ResourceId | ProviderFailure = fake.create_instance(_REQUEST)
    except ProviderCallError as error:
        result = error.failure
    assert fake.requests == [_REQUEST]
    if reply is Reply.LOST:
        assert fake.inventory[_REQUEST.attempt_label] == ResourceId(
            "testcloud", "pod_east:1"
        )
    return result


def _vast_outcome(reply: Reply) -> ResourceId | ProviderFailure:
    request = replace(_REQUEST, handle="2")
    transport = vast_creation(reply, request.attempt_label)
    client = scripted_client(transport)
    shape = build_instance_shape(request.image, request.disk_gb, request.attempt_label)
    try:
        result: ResourceId | ProviderFailure = ResourceId(
            "vast", str(create_instance(client, int(request.handle), shape))
        )
    except VastApiError as error:
        result = error.provider_failure
    (sent,) = transport.requests
    assert (sent.method, sent.url.rsplit("/api/", 1)[1]) == ("PUT", "v0/asks/2/")
    body = json.loads(sent.body or b"{}")
    assert body["cancel_unavail"] is True
    assert body == {
        "image": "image",
        "disk": 64,
        "label": "tool_xyz",
        "runtype": "ssh",
        "onstart": "touch /root/.no_auto_tmux",
        "target_state": "running",
        "cancel_unavail": True,
    }
    if reply is Reply.LOST:
        observed = find_instance_info(client, request.attempt_label)
        assert isinstance(observed, ExactMatch)
        assert observed.value.ref == ResourceId("vast", "71")
        assert [item.method for item in transport.requests] == ["PUT", "GET"]
    return result


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (Reply.OFFER_MISSING, ProviderFailure(FailureCause.OTHER, offer_gone=True)),
        (Reply.RATE_UNKNOWN, ProviderFailure(FailureCause.RATE_LIMIT)),
        (Reply.LOST, ProviderFailure(FailureCause.NETWORK)),
    ],
)
def test_create_failure_facts_do_not_authorize_replay(
    reply: Reply, expected: ProviderFailure
) -> None:
    assert _fake_outcome(reply) == _vast_outcome(reply) == expected
    assert not is_retryable(CallKind.CREATE, expected)


def test_only_confirmed_creation_returns_the_provider_qualified_id() -> None:
    assert _fake_outcome(Reply.CREATED) == ResourceId("testcloud", "pod_east:1")
    assert _vast_outcome(Reply.CREATED) == ResourceId("vast", "71")
