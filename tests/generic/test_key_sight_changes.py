#!/usr/bin/env python3
# Check that a record or attempt is not let go once the key stops passing.
"""A question put without a warning lets nothing go which would now carry one."""

from typing import TYPE_CHECKING

import pytest
from destroy_ledger import recorded
from destroy_records import instance
from forget_support import agreed
from key_sight_support import LOST, SEES, UNSHOWN, sighted_as, turning
from port_support import Port, at
from retry_quit_support import Scene, earned, untouched
from settle_attempt_support import FakeLookup, Operator, pending, status
from settle_run_support import run
from state_fixtures import bind

from compute_ops.core.forget_run import forget
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def test_forgetting_is_refused_once_the_key_stops_passing(
    installed_site: Site,
) -> None:
    instance(installed_site)
    access = turning(installed_site.bound, SEES, UNSHOWN)
    with pytest.raises(StateError, match=LOST):
        forget(Port([Presence.ABSENT]), access, at(), agreed())
    assert recorded(installed_site) == (("instance", "9"),)


def test_a_key_which_starts_passing_does_not_stop_forgetting(
    installed_site: Site,
) -> None:
    instance(installed_site)
    access = turning(installed_site.bound, UNSHOWN, SEES)
    forget(Port([Presence.ABSENT]), access, at(), agreed())
    assert recorded(installed_site) == ()


def test_an_attempt_is_not_released_once_the_key_stops_passing(
    tmp_path: Path,
) -> None:
    bound, attempt = pending(tmp_path)
    operator, access = Operator(), turning(bound, SEES, UNSHOWN)
    lookup = FakeLookup([CompleteNegative()])
    with pytest.raises(StateError, match=LOST):
        run(access, lookup, attempt.attempt_id, operator.confirmation())
    assert operator.asked == 1
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_retry_or_quit_releases_nothing_once_the_key_stops_passing(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    lookup, operator = FakeLookup([CompleteNegative()]), Operator("retry")
    scene = Scene(bound, earned(bound), lookup, operator)
    scene.proofs = (sighted_as(bound, SEES), sighted_as(bound, UNSHOWN))
    with pytest.raises(StateError, match=LOST):
        scene.decide()
    assert operator.asked == 1
    assert untouched(bound, scene.ticket)
