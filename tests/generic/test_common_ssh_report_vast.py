"""Vast publishes its transport and a lower-case machine block only when exact."""

import pytest

from compute_ops.providers.base.endpoint_kind import EndpointKind
from compute_ops.providers.base.provider_inventory import SshEndpoint
from compute_ops.providers.vast.instance_observation import instance_info

ROW: dict[str, object] = {
    "id": 19,
    "actual_status": "running",
    "ssh_host": "node.example",
    "ssh_port": 2210,
    "ssh_user": "operator",
}


def test_the_vast_route_is_a_proxy_that_supports_file_transfer() -> None:
    assert instance_info(ROW).endpoint == SshEndpoint(
        host="node.example",
        port=2210,
        user="operator",
        kind=EndpointKind.PROXY,
        file_transfer=True,
    )


def test_a_valid_machine_number_is_published_in_the_vast_block() -> None:
    assert instance_info({**ROW, "machine_id": 7}).extras == {"vast": {"machine_id": 7}}


@pytest.mark.parametrize("machine", [None, 0, -1, True, "7", 7.0])
def test_any_other_machine_value_publishes_nothing(machine: object) -> None:
    assert instance_info({**ROW, "machine_id": machine}).extras == {}
