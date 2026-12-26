#!/usr/bin/env python3
# Check which SSH endpoint a Vast instance record gives, with make pytest.
"""An omitted user is root; a doubtful user, host or port gives no endpoint."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.endpoint_kind import EndpointKind
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import SshEndpoint
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.vast.instance_inventory import get_instance_info
from compute_ops.providers.vast.instance_observation import instance_info

REF = ResourceId("vast", "19")
ROW: dict[str, object] = {
    "id": 19,
    "actual_status": "running",
    "ssh_host": "node.example",
    "ssh_port": 2210,
}


def _without(field: str) -> dict[str, object]:
    return {name: value for name, value in ROW.items() if name != field}


@pytest.mark.parametrize(
    ("reported", "user"),
    [
        ({}, "root"),
        ({"ssh_user": None}, "root"),
        ({"ssh_user": "operator"}, "operator"),
    ],
    ids=["absent", "null", "named"],
)
def test_the_vast_route_is_a_proxy_that_supports_file_transfer(
    reported: dict[str, object], user: str
) -> None:
    assert instance_info({**ROW, **reported}).endpoint == SshEndpoint(
        host="node.example",
        port=2210,
        user=user,
        kind=EndpointKind.PROXY,
        file_transfer=True,
    )


@pytest.mark.parametrize(
    "row",
    [
        {**ROW, "ssh_user": "-oX"},
        {**ROW, "ssh_user": ""},
        {**ROW, "ssh_user": 7},
        {**ROW, "ssh_user": True},
        {**ROW, "ssh_user": "Operator"},
        {**ROW, "ssh_user": "a.b"},
        _without("ssh_host"),
        _without("ssh_port"),
        {**ROW, "ssh_port": True},
    ],
)
def test_incomplete_or_ambiguous_endpoint_is_not_guessed(
    row: dict[str, object],
) -> None:
    transport = ScriptedTransport([ok(json.dumps({"instances": row}))])
    found = get_instance_info(scripted_client(transport), REF)
    assert isinstance(found, ExactMatch)
    assert found.value.endpoint is None
