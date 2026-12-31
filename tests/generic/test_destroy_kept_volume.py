#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_destroy_kept_volume.py
"""The explicit destroy still deletes a volume which cleanup recorded as kept."""

from typing import TYPE_CHECKING

from fake_terminal import FakeTerminal
from vast_volume_create_support import FRESH, OWNED, rig_of, sent
from vast_volume_create_wire import ONE, VOLUMES

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.destroy_send import VastDeletionPort
from compute_ops.providers.vast.volume_preview import volume_preview_for

if TYPE_CHECKING:
    from pathlib import Path

CREATES = [("PUT", VOLUMES), ("PUT", "/api/v0/asks/77/")]


def test_destroy_volume_still_deletes_a_kept_volume(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    wire.sharers = [5]
    rig.rent(FRESH)
    assert sent(wire) == [*CREATES, ("DELETE", ONE)]
    preview = volume_preview_for(rig.client, rig.access, 55)
    said = Confirmation(given_in_advance=True, input_stream=FakeTerminal())
    plan = Plan(said, DeleteBudget(1, 0), lambda _: None)
    target = Target(OWNED, ResourceKind.VOLUME)
    destroy(VastDeletionPort(rig.client), rig.access, target, preview, plan)
    assert sent(wire) == [*CREATES, ("DELETE", ONE), ("DELETE", VOLUMES)]
    assert wire.row is None
