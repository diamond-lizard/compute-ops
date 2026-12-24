#!/usr/bin/env python3
# Check an instance listed under another ID with a recorded label can be kept.
"""Real state throughout; the provider listing and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from adoption_recovery_support import facts
from destroy_records import instance
from destroy_support import site
from returned_adoption_checks import keep, rows
from returned_adoption_support import (
    delete_asked,
    manual_gone,
    rental_gone,
    vanished,
)
from returned_keeping_support import keep_as, released_with_volume
from state_fixtures import viewed

from compute_ops.core.adoption_clear import end_earlier
from compute_ops.core.adoption_state import read_local
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.resources import Target
from compute_ops.core.state.returned_instances import returned_instances
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

_RECORDS = "SELECT native_id, provenance FROM resource WHERE kind = 'instance'"


@pytest.mark.parametrize("past", [rental_gone, manual_gone])
def test_a_gone_record_with_the_label_gives_way(
    tmp_path: Path, past: Callable[[Site], str]
) -> None:
    place, operator = site(tmp_path), Operator()
    label = past(place)
    attempts = rows(place, "SELECT * FROM attempt")
    keep_as(place, "10", label, operator)
    assert "instance vast:9, which has this label" in operator.shown.getvalue()
    assert rows(place, _RECORDS) == [("10", "manual")]
    assert rows(place, "SELECT * FROM attempt") == attempts
    held = "SELECT instance_id, state FROM pin_slot ORDER BY slot"
    assert rows(place, held) == [("9", "retired"), ("10", "active")]


def test_a_present_record_with_the_label_stays_a_conflict(tmp_path: Path) -> None:
    place = site(tmp_path)
    label = instance(place).target.label
    before = facts(place)
    with pytest.raises(StateError, match="contradicts this target"):
        keep_as(place, "10", label)
    assert facts(place) == before


def _manual_gone_with_volume(place: Site) -> str:
    label = released_with_volume(place)
    saved = keep(place, label).resource
    delete_asked(place, saved)
    vanished(place, saved)
    return label


@pytest.mark.parametrize("past", [manual_gone, _manual_gone_with_volume])
def test_an_interrupted_keep_under_another_id_loses_no_record(
    tmp_path: Path, past: Callable[[Site], str]
) -> None:
    place = site(tmp_path)
    label, bound = past(place), place.bound
    listed = ResourceId("vast", "10")
    target = Target(listed, ResourceKind.INSTANCE, label)
    local = read_local(bound.root, bound.account, target, "compute_ops")
    with writer(bound.root) as owner:
        end_earlier(owner, Decision(local.stamp, bound.account, 30), target, local)
    assert rows(place, _RECORDS) == [("9", "manual")]
    with viewed(bound.root) as db:
        assert returned_instances(db, "vast", [(listed, label)])
    keep_as(place, "10", label)
    assert rows(place, _RECORDS) == [("10", "manual")]
