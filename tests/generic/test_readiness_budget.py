#!/usr/bin/env python3
# Check one readiness budget spans the endpoint lookup, startup, SSH and the pin.
"""A lookup that spends the budget, or a late startup, leaves no trusted pin."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from bootstrap_support import bootstrap_terms, run_of, target_of
from bootstrap_watch import facts_of
from fake_openssh import FakeOpenSsh
from fake_waiting import FakeClock
from readiness_fakes import World, ports_for
from rental_fixtures import running
from state_fixtures import bind, viewed
from test_rental_readiness import rental

from compute_ops.core.readiness_pin import bootstrap_pin
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget


def trust(fake: FakeOpenSsh, run: RentalRun, instance: Resource) -> None:
    terms = bootstrap_terms(fake, FakeClock())
    bootstrap_pin(run, instance, target_of(instance), *terms)


def test_a_settled_instance_is_never_bootstrapped_again(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        args = (run_of(run), run.confirm("4242"))
        trust(FakeOpenSsh(), *args)
        other = FakeOpenSsh("SHA256:other")
        with pytest.raises(StateError, match="recorded trust"):
            trust(other, *args)
        assert other.commands == []
    with viewed(bound.root) as db:
        saved = host_key(db, 1)
    assert saved is not None
    assert saved.file.fingerprint == "SHA256:first"


def test_a_run_cannot_finish_an_instance_it_did_not_create(tmp_path: Path) -> None:
    world = World()
    with rental(tmp_path) as (run, instance, target):
        other = replace(instance, attempt_id="f" * 32)
        with pytest.raises(StateError, match="this run's attempt"):
            ready_rental(run, other, lambda _: target, ports_for(world, lambda: target))
    assert world.fake.commands == []


def test_the_lookup_gets_and_spends_the_one_readiness_budget(tmp_path: Path) -> None:
    world, given = World(), []
    with rental(tmp_path) as (run, instance, target):

        def look(waiting: Waiting) -> SshTarget:
            given.append(waiting.timeout_seconds)
            world.clock.now += 100.0
            return target

        ready_rental(run, instance, look, ports_for(world, lambda: target))
    assert (given, world.waits) == ([600], [500.0])


@pytest.mark.parametrize(
    ("spent", "stall"), [(600.0, 0.0), (900.0, 0.0), (300.0, 300.0)]
)
def test_a_late_lookup_or_startup_leaves_no_pin_or_late_trust(
    tmp_path: Path, spent: float, stall: float
) -> None:
    world = World(stall=stall)
    with rental(tmp_path) as (run, instance, target):

        def look(_: Waiting) -> SshTarget:
            world.clock.now += spent
            return target

        with pytest.raises(InstanceNeverReadyError):
            ready_rental(run, instance, look, ports_for(world, lambda: target))
        root, facts = run.owner.root, facts_of(run.owner.root, instance)
    assert (facts.ssh_at, facts.pin_at, facts.completed_at) == (None, None, None)
    started = bool(stall)
    assert (facts.endpoint is not None, bool(world.fake.commands)) == (started,) * 2
    assert world.waits == ([300.0] if started else [])
    with viewed(root) as db:
        assert (host_key(db, 1), pending_pin(db, 1)) == (None, None)
