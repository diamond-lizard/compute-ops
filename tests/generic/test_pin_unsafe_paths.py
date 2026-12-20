#!/usr/bin/env python3
# Check known-hosts directories ssh would split or expand are refused up front.
"""Tests that an unsafe state root stops a rental before anything is sent."""

from dataclasses import replace
from pathlib import Path

import pytest
from bootstrap_support import (
    ENDPOINT,
    HOST,
    PORT,
    rental_run,
    run_of,
    target_of,
    wiring,
)
from fake_access import EchoTransport, access_in, nothing_recorded
from fake_client import scripted_client
from fake_openssh import FakeOpenSsh
from fake_rental import offer_answer, request
from fake_transport import ok
from fake_waiting import FakeClock
from readiness_support import account
from rental_fixtures import running
from retrieval_support import pinned
from state_fixtures import bind, decided

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.pin_bootstrap import begin_bootstrap
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import resume
from compute_ops.core.state.pin_slots import PinSlotError, inspect_pins
from compute_ops.core.usable_known_hosts import usable_known_hosts
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.readiness_bootstrap import bootstrap_ready
from compute_ops.providers.vast.rent import rent_named_offer


@pytest.mark.parametrize("name", ["my state", "100%"])
def test_a_root_ssh_would_split_or_expand_is_refused_before_any_create(
    tmp_path: Path, name: str
) -> None:
    parent = tmp_path / name
    access, bound, _ = access_in(parent)
    transport = EchoTransport([ok(offer_answer()), ok(offer_answer())])
    with pytest.raises(PinSlotError, match="different state root"):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(),
            Confirmation(given_in_advance=True),
        )
    assert len(transport.requests) == 2, "the offer was looked up and rechecked"
    assert nothing_recorded(bound.root)
    assert sorted(item.name for item in parent.iterdir()) == ["state"]
    assert list((bound.root / "active" / "known-hosts").iterdir()) == []


@pytest.mark.parametrize(
    "name", ["tab\there", 'quote"', "it's", "back\\slash", "$HOME"]
)
def test_each_character_ssh_would_interpret_is_refused(
    tmp_path: Path, name: str
) -> None:
    active = tmp_path / name
    (active / "known-hosts").mkdir(parents=True)
    with pytest.raises(PinSlotError, match="state root"):
        inspect_pins(active)


def test_a_root_renamed_unsafe_refuses_a_resumed_bootstrap_before_ssh(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    with running(bound) as run:
        instance = run.confirm("4242")
        begin_bootstrap(run_of(run), instance, ENDPOINT)
        attempt, resumed_at = run.attempt, run.now + 50
    moved = tmp_path / "my state"
    bound.root.rename(moved)
    fake = FakeOpenSsh()
    with writer(moved) as owner:
        resume(owner, decided(owner, bound.account, resumed_at), attempt.op_id)
        again = rental_run(owner, bound.account, attempt, resumed_at + 1)
        args = (account(), again, instance, target_of(instance))
        with pytest.raises(PinSlotError, match="state root"):
            bootstrap_ready(*args, wiring(fake, FakeClock()))
    assert fake.commands == []


def test_a_root_renamed_unsafe_gives_status_no_command(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    moved = tmp_path / "my state"
    held.bound.root.rename(moved)
    lookup = replace(held.lookup, root=moved)
    target = SshTarget(held.identity, HOST, PORT, private_key_path=Path("/keys/k"))
    assert usable_known_hosts(lookup, target) is None
