#!/usr/bin/env python3
# Check a bootstrap resumes from each durable step.
"""Tests for resuming a bootstrap that stopped at each durable step."""

from typing import TYPE_CHECKING

from bootstrap_support import (
    ENDPOINT,
    rental_run,
    run_of,
    target_of,
    wiring,
)
from bootstrap_watch import facts_of
from fake_openssh import FakeOpenSsh
from fake_waiting import FakeClock
from pin_fixtures import bootstrap_pending
from pin_support import slot_file
from readiness_support import account
from rental_fixtures import running
from state_fixtures import bind, decided, viewed

from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.pin_bootstrap import begin_bootstrap, record_connection
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import resume
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.providers.vast.readiness_bootstrap import bootstrap_ready

if TYPE_CHECKING:
    from pathlib import Path


def test_a_crash_between_recording_ssh_and_settling_the_pin_resumes(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    fake = FakeOpenSsh()
    with running(bound) as run:
        instance = run.confirm("4242")
        attempt = run.attempt
        rental = run_of(run)
        started = begin_bootstrap(rental, instance, ENDPOINT)
        first = HostKeyTrust.BOOTSTRAP
        probe = OpenSshTransport(started.known_hosts, fake, trust=first)
        probe.probe(target_of(instance))
        record_connection(rental, started)
        resumed_at = run.now + 50
    before = facts_of(bound.root, instance)
    with viewed(bound.root) as db:
        assert host_key(db, 1) is None
        assert pending_pin(db, 1) is not None
    with writer(bound.root) as owner:
        resume(owner, decided(owner, bound.account, resumed_at), attempt.op_id)
        again = rental_run(owner, bound.account, attempt, resumed_at + 1)
        args = (account(), again, instance, target_of(instance))
        seen = bootstrap_ready(*args, wiring(fake, FakeClock()))
    after = facts_of(bound.root, instance)
    assert seen.fingerprint == "SHA256:first"
    assert before.ssh_at is not None
    assert (after.ssh_at, after.fingerprint) == (before.ssh_at, "SHA256:first")
    with viewed(bound.root) as db:
        assert pending_pin(db, 1) is None


def test_a_crash_after_the_intent_and_before_the_file_resumes(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        instance = run.confirm("4242")
        bootstrap_pending(run, instance, ENDPOINT)
        assert not slot_file(bound.root).exists()
        args = (account(), run_of(run), instance, target_of(instance))
        seen = bootstrap_ready(*args, wiring(FakeOpenSsh(), FakeClock()))
    assert seen.fingerprint == "SHA256:first"
    assert slot_file(bound.root).stat().st_mode & 0o777 == 0o600
