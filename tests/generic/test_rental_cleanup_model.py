#!/usr/bin/env python3
# Check bounded failed-rental cleanups against an independent oracle, with pytest.
"""No trace deletes a pre-existing or unrelated volume, replays or restores power."""

from collections import Counter
from contextlib import suppress
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup
from fake_access import reopened
from installation_support import restore_copy
from rental_cleanup_cases_support import VOLUME, Case, cases, scene
from rental_cleanup_model_support import World
from rental_cleanup_oracle_support import expected
from rental_model_support import Killed
from rental_recovery_support import resumed, tries
from state_fixtures import bind

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rental_run import RentalRun


def nap(_: float) -> None:
    """Never really pause between tries."""


def world_of(case: Case) -> World:
    """Give the provider the volume a policy leaves and the hidden instance."""
    live = set() if case.policy == "none" else {("volume", VOLUME.native_id)}
    if case.inst:
        live.add(("instance", case.inst))
    return World(live, case.show, case.occupied, list(case.kills))


def step(run: RentalRun, bound: Bound, world: World, wait: Unresolved | None) -> None:
    """Run one real cleanup call; a kill ends it as a crash would."""
    resolved = Resolved(world, bound.account)
    with suppress(Killed):
        cleanup_rental(run, Lookup([world.look]), resolved, nap, original=wait)


def execute(bound: Bound, case: Case) -> World:
    """Run the first call, then one call per kill under a reacquired writer."""
    world = world_of(case)
    with scene(bound, case) as (run, wait):
        step(run, bound, world, wait)
    for _ in case.kills:
        with resumed(bound) as run:
            step(run, bound, world, None)
    return world


CASES = cases()


@pytest.mark.parametrize("case", CASES, ids=[c.name for c in CASES])
def test_a_cleanup_trace_matches_the_oracle(installed_bound: Bound, case: Case) -> None:
    world, model = execute(installed_bound, case), expected(case)
    assert world.sends == model.sends
    assert world.live == model.live
    used = Counter(kind for kind, _, _ in tries(installed_bound))
    assert used == Counter(model.used)
    if case.policy != "fresh":
        assert ("volume", VOLUME.native_id) not in world.sends


@pytest.mark.parametrize("kill", ["before", "after"])
def test_restored_authority_never_sends_or_spends(tmp_path: Path, kill: str) -> None:
    case = Case("fresh", None, "never", "neg", occupied=True, kills=(kill,))
    bound = bind(tmp_path)
    world = world_of(case)
    with scene(bound, case) as (run, wait):
        step(run, bound, world, wait)
    before = (list(world.sends), tries(bound))
    restore_copy(bound.root, local_evidence(bound.root).observed)
    with pytest.raises(StateError), resumed(bound) as run:
        step(run, bound, world, None)
    found = {"vast": Resolved(world, bound.account)}
    with writer(bound.root) as owner:
        resume_interrupted(owner, reopened(bound), found.get, nap)
    assert (world.sends, tries(bound)) == before
