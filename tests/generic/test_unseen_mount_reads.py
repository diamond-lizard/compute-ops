#!/usr/bin/env python3
# Check a volume rental whose instance is missed by the reads of its mount stage.
"""Real state and the adapter's endpoint read; guest, ssh and HTTP are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from bootstrap_support import run_of, target_of
from fake_client import scripted_client
from readiness_fakes import World, ports_for
from rental_fixtures import running
from state_fixtures import bind
from test_rental_readiness import ATTACHED
from test_unseen_startup import Hiding
from unheeded_support import unheeded
from vast_rental_wire_support import RUNNING

from compute_ops.core.readiness_terms import AttachmentNotVerifiedError
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.providers.vast.rental_adapter_readiness import Reach
from compute_ops.providers.vast.rental_adapter_runtime import Runtime

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.readiness import Readiness


def mounted(tmp_path: Path, wire: Hiding, world: World) -> Readiness:
    """Run a volume rental whose later endpoint reads are the Vast adapter's."""
    bound = bind(tmp_path)
    wire.record = {**RUNNING, "label": "rented"}
    runtime = Runtime(scripted_client(wire), lambda _: bound.account, bound.root)
    with running(bound, ATTACHED) as run:
        instance = run.confirm("4242")
        target = target_of(instance)
        base = ports_for(world, lambda: target)
        key, reader = target.private_key_path, base.boot.reader
        reach = Reach(runtime, key, base.waiting, world.fake, reader)
        ports = replace(base, resolve=reach.ports(instance, unheeded).resolve)
        return ready_rental(run_of(run), instance, lambda _: target, ports)


@pytest.mark.parametrize(("misses", "listed"), [({1}, True), ({1, 2}, None)])
def test_a_missed_read_with_a_live_or_unreadable_listing_is_read_again(
    tmp_path: Path, misses: set[int], *, listed: bool | None
) -> None:
    wire, world = Hiding(misses, listed=listed), World()
    assert mounted(tmp_path, wire, world).completed_at is not None
    assert len(world.seen) == 1
    assert wire.reads > max(misses)


def test_waiting_for_the_endpoint_stays_inside_the_mount_stage(tmp_path: Path) -> None:
    wire, world = Hiding(range(10**6), listed=True), World()
    began = world.clock.now
    with pytest.raises(AttachmentNotVerifiedError) as raised:
        mounted(tmp_path, wire, world)
    # The mount stage has 120 seconds; the whole readiness wait has 600.
    assert world.clock.now - began <= 120.0
    assert world.seen == []
    assert reason(raised.value) == (
        "AttachmentNotVerifiedError: the instance did not become ready; volume mount "
        "stage timed out: no verified attachment of vast:0011 at /data dir on "
        "vast:4242 within 120s; last seen: the provider reported no endpoint before "
        "the deadline"
    )
