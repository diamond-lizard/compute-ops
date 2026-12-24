#!/usr/bin/env python3
# Check the exact Vast create request and the capacity quotes behind a rental.
"""Orders ship only exactly as accepted; capacity is never swapped for another."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from rental_selection_support import NEED, mounted, offer
from rental_selection_terms_support import ASK, held
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import ROOM

from compute_ops.core.rent_orders import InstanceOrder
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import RejectionCertainty
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.rental_adapter_requests import OrderError, instance_call
from compute_ops.providers.vast.rental_adapter_runtime import Runtime
from compute_ops.providers.vast.rental_adapter_volumes import Volumes

if TYPE_CHECKING:
    from pathlib import Path

PLAN, NINE, ID = held(offer()), ResourceId("vast", "9"), "a" * 32
OPEN = AttemptStatus.UNCONFIRMED
ATTEMPT = Attempt(ID, ID, "vast", "compute_ops_x", OPEN, PLAN.terms, None, None)
BASE = InstanceOrder(ATTEMPT, PLAN, "img", None)
MOUNTED = replace(PLAN, policy=mounted(existing=NINE))
CHEAP = {**ROOM, "id": 334, "storage_cost": 0.039375, "storage_total_cost": 0.007}
OTHER = {**CHEAP, "id": 335, "machine_id": 21, "storage_total_cost": 0.001}
DISK = replace(PLAN, request=replace(ASK, need=replace(NEED, disk_gb=65)))
OFFER = replace(ATTEMPT, quote=replace(PLAN.terms, handle="78"))
BODY = {"image": "img", "disk": 64, "label": "compute_ops_x", "runtype": "ssh"}
BODY |= {"onstart": "touch /root/.no_auto_tmux", "target_state": "running"}
BODY |= {"cancel_unavail": True}


def test_the_instance_request_is_exactly_the_accepted_terms() -> None:
    call = instance_call(BASE)
    assert call.offer_id == 77
    assert call.shape == BODY
    assert call.shape["cancel_unavail"] is True


def test_an_attached_volume_uses_the_existing_wire_shape() -> None:
    call = instance_call(replace(BASE, plan=MOUNTED, volume=NINE))
    info = {"create_new": False, "volume_id": 9, "mount_path": "/data"}
    assert call.shape == BODY | {"volume_info": info}
    assert call.shape["cancel_unavail"] is True


@pytest.mark.parametrize(
    "order",
    [
        replace(BASE, image="other"),
        replace(BASE, volume=NINE),
        replace(BASE, plan=MOUNTED),
        replace(BASE, plan=DISK),
        replace(BASE, attempt=OFFER),
        replace(BASE, plan=MOUNTED, volume=ResourceId("vast", "True")),
        replace(BASE, plan=MOUNTED, volume=ResourceId("vast", "09")),
    ],
    ids=["image", "stray", "missing", "disk", "offer", "bool", "alias"],
)
def test_an_order_that_differs_from_the_accepted_terms_is_not_shaped(
    order: InstanceOrder,
) -> None:
    with pytest.raises(OrderError):
        instance_call(order)


def test_a_refused_order_is_a_proven_refusal_and_sends_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    run = Runtime(rig.client, rig.owner, rig.access.root)
    with pytest.raises(ProviderCallError) as caught:
        run.send_instance(replace(BASE, image="other"))
    assert caught.value.failure.rejection is RejectionCertainty.PROVEN_REJECTED
    assert rig.wire.requests == []


def test_unnamed_capacity_takes_the_cheapest_on_the_machine(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.wire.rooms += [CHEAP, OTHER]
    assert Volumes(rig.client).quote(offer(), 128, None).handle == "334"


def test_named_capacity_is_never_replaced_by_a_cheaper_one(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.wire.rooms.append(CHEAP)
    volumes = Volumes(rig.client)
    assert volumes.quote(offer(), 128, "333").handle == "333"
    with pytest.raises(SelectionError) as caught:
        volumes.quote(offer(), 128, "999")
    assert caught.value.reason is Refusal.VOLUME
