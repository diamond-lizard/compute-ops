#!/usr/bin/env python3
# Check one Vast rental from preview to ready on real state and scripted HTTP.
"""Only the wire and ssh are fakes; a changed fact after consent sends nothing."""

import json
from typing import TYPE_CHECKING

import pytest
from rental_selection_support import key
from state_fixtures import committed
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.http_types import NetworkFailureError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

LOST = NetworkFailureError("PUT", "https://console.vast.ai/api/v0/asks/77/", "reset")
SHAPE = {"image": "img", "disk": 64, "runtype": "ssh"}
SHAPE |= {"onstart": "touch /root/.no_auto_tmux", "target_state": "running"}
SHAPE |= {"cancel_unavail": True}


def bump(rig: Rig) -> None:
    with writer(rig.access.root) as owner, committed(owner, rig.bound.account) as db:
        db.execute("UPDATE installation SET revision = revision")


def test_a_no_volume_rental_is_ready_after_one_exact_create(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    result = rig.rent()
    assert result.status is Status.RENTED
    done = result.delivery
    assert done is not None
    assert done.status is Delivered.READY
    assert done.instance is not None
    assert done.readiness is not None
    assert done.readiness.completed_at is not None
    (create,) = rig.wire.sent("PUT")
    body = json.loads(create.body or b"{}")
    label = body.pop("label")
    assert body == SHAPE
    assert body["cancel_unavail"] is True
    assert label.startswith("compute_ops_")
    assert done.instance.target == Target(
        ResourceId("vast", str(NEW)), ResourceKind.INSTANCE, label
    )
    assert rig.owner.clients
    assert all(client is rig.client for client in rig.owner.clients)


@pytest.mark.parametrize(
    "change",
    [
        lambda rig: rig.wire.offers[0].update(dph_total=0.5),
        lambda rig: setattr(rig, "key", key("b")),
        bump,
    ],
    ids=["offer", "key", "local"],
)
def test_a_change_after_consent_sends_nothing(
    tmp_path: Path, change: Callable[[Rig], object]
) -> None:
    rig = Rig(tmp_path)
    result = rig.rent(change=change)
    assert result.status is Status.STALE
    assert result.delivery is None
    assert not rig.wire.sent("PUT")


def test_a_lost_reply_is_recovered_by_label_and_never_sent_again(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    rig.wire.reply = LOST
    result = rig.rent()
    (create,) = rig.wire.sent("PUT")
    label = json.loads(create.body or b"{}")["label"]
    done = result.delivery
    assert result.status is Status.RENTED
    assert done is not None
    assert done.status is Delivered.READY
    assert done.instance is not None
    exact = Target(ResourceId("vast", str(NEW)), ResourceKind.INSTANCE, label)
    assert done.instance.target == exact
