#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_shared_volume_look.py
"""The look for other users costs one try and uses what either list still says."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_volume_create_support import FRESH, rig_of, sent
from vast_volume_create_wire import LOST, ONE, VOLUMES

from compute_ops.core.deletion_port import Target
from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.destroy_send import VastDeletionPort

if TYPE_CHECKING:
    from pathlib import Path


def test_a_failing_volume_list_is_tried_once_before_the_instance_delete(
    tmp_path: Path,
) -> None:
    rig, wire = rig_of(tmp_path)
    wire.exited, wire.blind = True, True
    done = rig.rent(FRESH).delivery
    assert done is not None
    assert done.status is Delivered.FAILED
    creates = [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]
    assert sent(wire) == [*creates, ("DELETE", ONE), ("DELETE", VOLUMES)]
    routes = [(r.method, urlsplit(r.url).path) for r in wire.requests]
    start, end = routes.index(creates[1]), routes.index(("DELETE", ONE))
    assert routes[start:end].count(("GET", VOLUMES)) == 1


def test_an_instance_naming_the_volume_counts_when_its_list_fails() -> None:
    page = (
        '{"instances":[{"id":5,"volume_info":[{"id":11}]}],'
        '"total_instances":1,"next_token":null}'
    )
    transport = ScriptedTransport([LOST, ok(page)])
    volume = Target(ResourceId("vast", "11"), ResourceKind.VOLUME)
    port = VastDeletionPort(scripted_client(transport))
    assert port.users(volume, once=True) == (ResourceId("vast", "5"),)
    assert len(transport.requests) == 2
