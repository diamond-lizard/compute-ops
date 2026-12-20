#!/usr/bin/env python3
# Check the keys a bootstrap must not trust.
"""Tests for the keys a bootstrap must not trust."""

from typing import TYPE_CHECKING

import pytest
from bootstrap_support import ENDPOINT, run_of, target_of, wiring
from bootstrap_watch import facts_of
from fake_openssh import FakeOpenSsh
from fake_waiting import FakeClock
from pin_support import slot_file, write_key
from readiness_support import account
from rental_fixtures import running
from state_fixtures import bind, viewed

from compute_ops.core.pin_bootstrap import begin_bootstrap
from compute_ops.core.ssh_errors import HostKeyChangedError
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.readiness_bootstrap import bootstrap_ready

if TYPE_CHECKING:
    from pathlib import Path


def test_a_key_that_differs_from_the_one_in_the_slot_is_refused(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        instance = run.confirm("4242")
        rental = run_of(run)
        started = begin_bootstrap(rental, instance, ENDPOINT)
        write_key(started.known_hosts, "SHA256:old")
        args = (account(), rental, instance, target_of(instance))
        fake = FakeOpenSsh("SHA256:new")
        with pytest.raises(HostKeyChangedError) as raised:
            bootstrap_ready(*args, wiring(fake, FakeClock()))
    assert "vast:4242" in str(raised.value)
    with viewed(bound.root) as db:
        assert host_key(db, 1) is None
        assert pending_pin(db, 1) is not None
    assert facts_of(bound.root, instance).ssh_at is None


def test_an_unreadable_fingerprint_is_not_trust(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    fake = FakeOpenSsh()
    fake.keygen_fails = True
    with running(bound) as run:
        instance = run.confirm("4242")
        args = (account(), run_of(run), instance, target_of(instance))
        with pytest.raises(PinSlotError, match="fingerprints"):
            bootstrap_ready(*args, wiring(fake, FakeClock()))
        with viewed(bound.root) as db:
            assert host_key(db, 1) is None
            assert pending_pin(db, 1) is not None
        facts = facts_of(bound.root, instance)
        assert (facts.ssh_at is not None, facts.pin_at) == (True, None)
        fake.keygen_fails = False
        seen = bootstrap_ready(*args, wiring(fake, FakeClock()))
    assert seen.fingerprint == "SHA256:first"


def test_an_occupied_slot_is_refused_and_a_rerun_never_uses_it(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    fake = FakeOpenSsh()
    with running(bound) as run:
        instance = run.confirm("4242")
        write_key(slot_file(bound.root), "SHA256:old")
        before = slot_file(bound.root).read_bytes()
        args = (account(), run_of(run), instance, target_of(instance))
        with pytest.raises(PinSlotError, match="already exists"):
            bootstrap_ready(*args, wiring(fake, FakeClock()))
        with viewed(bound.root) as db:
            assert (host_key(db, 1), pending_pin(db, 1)) == (None, None)
        with pytest.raises(StateError, match="already started"):
            bootstrap_ready(*args, wiring(fake, FakeClock()))
    assert fake.commands == []
    assert slot_file(bound.root).read_bytes() == before
