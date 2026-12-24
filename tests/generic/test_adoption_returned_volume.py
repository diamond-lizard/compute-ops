#!/usr/bin/env python3
# Check keeping an instance also keeps the volume its rental created.
"""Real state; the later rent's recheck fails the test on any delete request."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from create_attempt_support import Lookup
from destroy_answers import LISTED
from destroy_records import fresh_rental
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from rental_later_recovery_support import recover
from resource_fixtures import absent, live
from returned_adoption_checks import keep
from returned_adoption_support import vanished
from returned_keeping_support import cleanups, released_with_volume
from state_fixtures import viewed

from compute_ops.core.adoption_clear import end_earlier
from compute_ops.core.adoption_state import read_local
from compute_ops.core.state.adoption_past import kept_volumes
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.resources import Target
from compute_ops.providers.base import provider_observation as obs
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.volume_preview import volume_preview_for

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.adoption_types import AdoptionResult

VOLUME = ResourceId("vast", "11")


def _owed(place: Site) -> str:
    _, machine = fresh_rental(place)
    vanished(place, machine)
    assert cleanups(place) == [("required", "required")]
    return machine.target.label


def _no_later_delete(place: Site) -> None:
    found, port = recover(place.bound, Lookup([obs.CompleteNegative()]))
    assert (found.handled, port.looked) == ((), [])


@pytest.mark.parametrize("make", [_owed, released_with_volume])
def test_an_owed_volume_is_named_kept_and_never_deleted_later(
    tmp_path: Path, make: Callable[[Site], str]
) -> None:
    place, operator = site(tmp_path), Operator()
    done: AdoptionResult = keep(place, make(place), operator)
    text = operator.shown.getvalue()
    assert "Volume vast:11 of its rental is kept: it keeps billing" in text
    assert "destroy-volume vast:11" in text
    assert done.volumes == (VOLUME,)
    assert cleanups(place) == [("settled", "settled")]
    _no_later_delete(place)


def test_an_interruption_after_the_first_write_leaves_the_volume_alone(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = _owed(place)
    bound = place.bound
    target = Target(ResourceId("vast", "9"), ResourceKind.INSTANCE, label)
    local = read_local(bound.root, bound.account, target, "compute_ops")
    with writer(bound.root) as owner:
        decision = Decision(local.stamp, bound.account, 30)
        assert end_earlier(owner, decision, target, local)
    _no_later_delete(place)
    with viewed(bound.root) as db:
        assert kept_volumes(db, target) == (VOLUME,)
    assert keep(place, label).volumes == (VOLUME,)


def test_a_destroy_volume_preview_warns_after_the_instance_is_kept(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    _, machine = fresh_rental(place, unseen=True)
    absent(place.bound, live(machine), 20, forget=True)
    bound = place.bound
    with writer(bound.root) as owner:
        dispose(owner, bound.account, machine.target.identity, 30)
    keep(place, machine.target.label)
    client = scripted_client(ScriptedTransport([LISTED]))
    detail = volume_preview_for(client, place.access, 11).detail
    assert "a rental attached it to instance vast:9, which has a record" in detail
