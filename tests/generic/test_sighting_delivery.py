#!/usr/bin/env python3
# Check what a paid delivery records about the instance it created.
"""Startup reads and wait lookups count; a create reply alone does not."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from bootstrap_support import Ticks, target_of
from create_attempt_support import LOST, Lookup, exact
from fake_waiting import FakeClock, instant_waiting
from rent_delivery_support import Site, plan_of, ports_of
from rental_fixtures import running
from rental_selection_terms_support import ASK
from sighting_support import seen_ids, sightings
from state_fixtures import bind
from test_rent_delivery import go
from unheeded_support import unheeded

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.rental_sighting import sighting
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import NoReturn

    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.ssh_target import SshTarget


def _refused_twice(
    resource: Resource, seen: Callable[[], None], _: object
) -> SshTarget:
    for _attempt in range(2):
        with pytest.raises(StateError, match="execution lock"):
            seen()
    return target_of(resource)


def test_the_startup_sighting_is_committed_once(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as execution:
        found = execution.confirm("9")
        run = RentalRun(execution.owner, bound.account, Ticks(50), execution.attempt)

        def twice(resource: Resource, seen: Callable[[], None], _: object) -> SshTarget:
            seen()
            execution.finish()  # any further step would now be refused
            seen()
            return target_of(resource)

        sighting(run, twice, found, unheeded)(instant_waiting(FakeClock()))
    assert sightings(bound.root) == [(50, "9")]
    assert run.clock() == 51


def test_a_failed_first_sighting_propagates_and_is_retried(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as execution:
        found = execution.confirm("9")
        run = RentalRun(execution.owner, bound.account, Ticks(50), execution.attempt)
        execution.finish()
        sighting(run, _refused_twice, found, unheeded)(instant_waiting(FakeClock()))
    assert sightings(bound.root) == []


@pytest.mark.parametrize("read", [True, False])
@pytest.mark.parametrize("lost_reply", [True, False])
def test_delivery_records_startup_reads_and_wait_lookups(
    tmp_path: Path, *, read: bool, lost_reply: bool
) -> None:
    def no_endpoint(found: Resource, seen: Callable[[], None], _: object) -> NoReturn:
        if read:
            seen()
        raise InstanceNeverReadyError(found.target.identity, 1.0, "no endpoint")

    found = Lookup([exact("4242") if lost_reply else CompleteNegative()])
    place = Site(parent=tmp_path, port=None, lookup=found)
    if lost_reply:
        place.instances = [LOST]
    done = go(place, plan_of(place, ASK), replace(ports_of(place), target=no_endpoint))
    assert done.status is Status.FAILED
    assert seen_ids(place.access.root) == (["4242"] if read or lost_reply else [])
