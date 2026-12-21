#!/usr/bin/env python3
# Check one rental's readiness from SSH to completion on real disposable state.
"""Independent deadlines, exact evidence and refusals, with fake time and probes."""

from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

import pytest
from attempt_support import MOUNT, POLICY
from bootstrap_support import run_of, target_of
from bootstrap_watch import facts_of
from readiness_fakes import OTHER, VOLUME, World, ports_for
from rental_fixtures import running
from state_fixtures import bind

from compute_ops.core import readiness_terms as terms
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base import provider_inventory as pi

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.ssh_target import SshTarget

ATTACHED = replace(POLICY, attachment=replace(MOUNT, path="/data dir", existing=VOLUME))
UNCLEAR, NOT_VERIFIED = pi.IdentityResult.INCONCLUSIVE, terms.AttachmentNotVerifiedError
REJECTED, MISMATCH = terms.AttachmentRejectedError, pi.IdentityResult.MISMATCH


@contextmanager
def rental(
    tmp_path: Path, policy: Rental = ATTACHED
) -> Iterator[tuple[RentalRun, Resource, SshTarget]]:
    """Run a confirmed instance under its writer; yield the run and how to reach it."""
    with running(bind(tmp_path), policy) as run:
        instance = run.confirm("4242")
        yield run_of(run), instance, target_of(instance)


@pytest.mark.parametrize(
    ("policy", "achieved", "reads"),
    [(POLICY, None, 0), (ATTACHED, MountLevel.EXACT, 1)],
)
def test_a_rental_completes_with_the_evidence_it_was_promised(
    tmp_path: Path, policy: Rental, achieved: MountLevel | None, reads: int
) -> None:
    world = World()
    with rental(tmp_path, policy) as (run, instance, target):
        facts = ready_rental(run, instance, target, ports_for(world, lambda: target))
    assert (facts.achieved, facts.completed_at is not None) == (achieved, True)
    assert (len(world.seen), world.waits) == (reads, [600])
    assert all(
        pin.saved.file.fingerprint == "SHA256:first" for _, pin, *_ in world.seen
    )


def test_a_stalled_startup_does_not_shorten_the_mount_stage(tmp_path: Path) -> None:
    world = World(stall=500.0, attached=())
    with rental(tmp_path) as (run, instance, target), pytest.raises(NOT_VERIFIED):
        ready_rental(run, instance, target, ports_for(world, lambda: target))
    assert (world.timeouts[0], world.timeouts[-1]) == (120.0, 10.0)


@pytest.mark.parametrize(
    ("build", "error"),
    [
        (partial(World, ref=OTHER), REJECTED),
        (partial(World, identity=MISMATCH), REJECTED),
        (partial(World, identity=UNCLEAR), NOT_VERIFIED),
    ],
)
def test_wrong_or_unknown_evidence_leaves_no_mount_evidence(
    tmp_path: Path, build: Callable[[], World], error: type[Exception]
) -> None:
    world = build()
    with rental(tmp_path) as (run, instance, target):
        with pytest.raises(error):
            ready_rental(run, instance, target, ports_for(world, lambda: target))
        facts = facts_of(run.owner.root, instance)
    state = (facts.pin_at is not None, facts.mount_at, facts.completed_at)
    assert state == (True, None, None)


def test_a_run_cannot_finish_an_instance_it_did_not_create(tmp_path: Path) -> None:
    world = World()
    with rental(tmp_path) as (run, instance, target):
        other = replace(instance, attempt_id="f" * 32)
        with pytest.raises(StateError, match="this run's attempt"):
            ready_rental(run, other, target, ports_for(world, lambda: target))
    assert world.fake.commands == []
