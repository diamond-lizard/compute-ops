#!/usr/bin/env python3
# Check a recycled address never shares another instance's key.
"""Tests that an address recycled for another instance never shares its key."""

from typing import TYPE_CHECKING

from bootstrap_support import ENDPOINT, run_of, target_of, wiring
from bootstrap_watch import completed
from fake_openssh import FakeOpenSsh, keys_in
from fake_waiting import FakeClock
from pin_support import slot_file
from readiness_support import account
from rental_fixtures import running
from state_fixtures import viewed

from compute_ops.core.state.pins import host_key
from compute_ops.providers.vast.readiness_bootstrap import bootstrap_ready

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_a_different_instance_at_the_same_address_gets_its_own_slot(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    slots = []
    for native_id, key in (("4242", "SHA256:first"), ("4343", "SHA256:second")):
        with running(bound) as run:
            instance = run.confirm(native_id)
            args = (account(), run_of(run), instance, target_of(instance))
            bootstrap_ready(*args, wiring(FakeOpenSsh(key), FakeClock()))
            completed(run, instance)
        assert instance.slot is not None
        slots.append(instance.slot)
    assert slots == [1, 2]
    assert keys_in(slot_file(bound.root, 1)) == ["SHA256:first"]
    assert keys_in(slot_file(bound.root, 2)) == ["SHA256:second"]
    with viewed(bound.root) as db:
        first, second = host_key(db, 1), host_key(db, 2)
    assert first is not None
    assert second is not None
    assert first.file.target.endpoint == second.file.target.endpoint == ENDPOINT
    assert first.file.target.instance != second.file.target.instance
