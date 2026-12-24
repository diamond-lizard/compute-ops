#!/usr/bin/env python3
# Check keeping needs an answer which still stands when it is written.
"""Real state throughout; the provider listing and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from adoption_recovery_support import facts
from destroy_records import instance
from destroy_support import site
from resource_fixtures import absent, live
from returned_adoption_checks import current, keep
from returned_adoption_support import deleted, manual_gone, rental_gone, vanished

from compute_ops.core.adoption_types import AdoptionDeclinedError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site


@pytest.mark.parametrize("past", [rental_gone, manual_gone, deleted])
def test_declining_changes_nothing(tmp_path: Path, past: Callable[[Site], str]) -> None:
    place = site(tmp_path)
    label = past(place)
    before = (facts(place), current(place))
    with pytest.raises(AdoptionDeclinedError):
        keep(place, label, Operator("no"))
    assert (facts(place), current(place)) == before


def test_a_record_forgotten_while_asked_voids_the_answer(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = instance(place)
    vanished(place, found)
    after: list[object] = []

    def forget() -> None:
        absent(place.bound, live(found), 25, forget=True)
        after.append(facts(place))

    with pytest.raises(StateError, match="changed since you answered"):
        keep(place, found.target.label, Operator(during=forget))
    assert [facts(place)] == after
