#!/usr/bin/env python3
# Check that a mount path with U+FFFD never matches another one, with make pytest.
"""The guest's bytes are decoded as in a real read; nothing contacts a provider."""

import sys
from dataclasses import replace
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from rental_selection_market_support import NEW, Market
from rental_selection_state_support import blocked
from rental_selection_support import POLICY, offer
from rental_selection_terms_support import held
from vast_rental_adapter_support import Rig

from compute_ops.core.command_runner import run_command
from compute_ops.core.guest_mounts import observe_mount
from compute_ops.core.guest_path import is_requestable_mount_path
from compute_ops.core.rent_orders import InstanceOrder
from compute_ops.core.rental_selection_types import Refusal
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.core.state.rental import Attachment, MountLevel
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import GuestMount
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.rental_adapter_requests import OrderError, instance_call
from compute_ops.providers.vast.rental_adapter_runtime import Runtime

if TYPE_CHECKING:
    from pathlib import Path

TABLE = (
    "import sys; sys.stdout.buffer.write("
    "b'36 25 8:1 / /volume rw - ext4 /dev/vdb1 rw\\n'"
    "b'37 25 8:2 / /mnt/a\\xff rw - ext4 /dev/vdb2 rw\\n')"
)
REPLACED = "/mnt/a\ufffd"


def test_an_invalid_byte_in_a_mount_point_matches_no_requestable_path() -> None:
    table = run_command([sys.executable, "-I", "-B", "-c", TABLE]).stdout
    assert f" {REPLACED} rw " in table
    assert not is_requestable_mount_path(REPLACED)
    assert is_requestable_mount_path("/mnt/a")
    assert observe_mount(table, "/mnt/a") == CompleteNegative()
    volume = GuestMount(path=PurePosixPath("/volume"), source="/dev/vdb1", root="/")
    assert observe_mount(table, "/volume") == ExactMatch(volume)


def test_a_mount_path_with_u_fffd_is_refused_before_any_network_call(
    tmp_path: Path,
) -> None:
    attachment = Attachment(REPLACED, MountLevel.EXACT, 120)
    request = replace(NEW, policy=replace(POLICY, attachment=attachment))
    market = Market()
    assert blocked(tmp_path, market, request) is Refusal.INPUT
    assert market.calls == []


def test_the_adapter_sends_nothing_for_a_mount_path_with_u_fffd(
    tmp_path: Path,
) -> None:
    volume, op, plan = ResourceId("vast", "9"), "a" * 32, held(offer())
    attachment = Attachment(REPLACED, MountLevel.EXACT, 120, volume)
    plan = replace(plan, policy=replace(POLICY, attachment=attachment))
    state = AttemptStatus.UNCONFIRMED
    attempt = Attempt(op, op, "vast", "compute_ops_x", state, plan.terms, None, None)
    order = InstanceOrder(attempt, plan, "img", volume)
    with pytest.raises(OrderError, match="its mount"):
        instance_call(order)
    rig = Rig(tmp_path)
    with pytest.raises(ProviderCallError):
        Runtime(rig.client, rig.owner, rig.access.root).send_instance(order)
    assert rig.wire.requests == []
