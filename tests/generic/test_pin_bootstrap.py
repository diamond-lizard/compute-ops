#!/usr/bin/env python3
# Check only the first key is trusted, under a pending intent.
"""Tests for trusting a new rental's first host key, and only that one."""

from typing import TYPE_CHECKING

import pytest
from bootstrap_support import (
    ENDPOINT,
    run_of,
    target_of,
    wiring,
)
from bootstrap_watch import facts_of, watching
from fake_openssh import FakeOpenSsh
from fake_waiting import FakeClock
from pin_support import slot_file
from readiness_fakes import World, ports_for
from readiness_support import account
from rental_fixtures import running
from state_fixtures import bind, viewed

from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.readiness_bootstrap import bootstrap_ready

if TYPE_CHECKING:
    from pathlib import Path


def test_the_first_key_is_trusted_while_the_intent_is_pending(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    fake = FakeOpenSsh()
    pending: list[bool] = []
    with running(bound) as run:
        fake.during = watching(run.owner, pending)
        instance = run.confirm("4242")
        args = (account(), run_of(run), instance, target_of(instance))
        seen = bootstrap_ready(*args, wiring(fake, FakeClock()))
    assert seen.fingerprint == "SHA256:first"
    assert len(pending) >= 2, "both the connection and the key reading ran"
    assert all(pending), "no connection or key reading ran without the intent"
    ssh = [command for command in fake.commands if command[0] == "ssh"]
    assert all("StrictHostKeyChecking=accept-new" in command for command in ssh)
    with viewed(bound.root) as db:
        saved = host_key(db, 1)
        assert pending_pin(db, 1) is None
    assert saved is not None
    assert (saved.file, saved.file.target.endpoint) == (seen, ENDPOINT)
    facts = facts_of(bound.root, instance)
    assert (facts.ssh_at is not None, facts.fingerprint) == (True, "SHA256:first")
    assert slot_file(bound.root).stat().st_mode & 0o777 == 0o600


def test_a_settled_instance_is_never_bootstrapped_again(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        instance = run.confirm("4242")
        args = (account(), run_of(run), instance, target_of(instance))
        bootstrap_ready(*args, wiring(FakeOpenSsh(), FakeClock()))
        other = FakeOpenSsh("SHA256:other")
        with pytest.raises(StateError, match="recorded trust"):
            bootstrap_ready(*args, wiring(other, FakeClock()))
        assert other.commands == []
    with viewed(bound.root) as db:
        saved = host_key(db, 1)
    assert saved is not None
    assert saved.file.fingerprint == "SHA256:first"


@pytest.mark.parametrize("how", ["interrupt", "stall", "read"])
def test_an_interrupted_or_late_bootstrap_is_left_to_recovery(
    tmp_path: Path, how: str
) -> None:
    late = how != "interrupt"

    def during() -> None:
        if not late:
            raise KeyboardInterrupt
        if how == "read" and world.fake.commands[-1][0] == "ssh-keygen":
            world.clock.now += 700.0

    world = World(stall=700.0 * (how == "stall"), fake=FakeOpenSsh(during=during))
    with running(bind(tmp_path)) as run:
        instance = run.confirm("4242")
        target = target_of(instance)
        ports = ports_for(world, lambda: target)
        with pytest.raises(InstanceNeverReadyError if late else KeyboardInterrupt):
            ready_rental(run_of(run), instance, target, ports)
        sent = len(world.fake.commands)
        with pytest.raises(StateError, match="recover_rental"):
            ready_rental(run_of(run), instance, target, ports)
        facts = facts_of(tmp_path / "state", instance)
    assert len(world.fake.commands) == sent
    assert (facts.endpoint, facts.pin_at, facts.mount_at) == (ENDPOINT, None, None)
    with viewed(tmp_path / "state") as db:
        assert (host_key(db, 1), pending_pin(db, 1) is None) == (None, late)
