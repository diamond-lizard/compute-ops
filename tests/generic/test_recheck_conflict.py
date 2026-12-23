#!/usr/bin/env python3
# Check a later rent's recheck that meets an already recorded ID, with make pytest.
"""The conflict is reported and leaves the attempt unresolved with its candidate."""

from typing import TYPE_CHECKING

from attempt_support import EMPTY_PINS, POLICY
from create_attempt_support import Lookup, exact
from rental_later_recovery_support import interrupted, recover, rows
from state_fixtures import committed

from compute_ops.core.rental_recovery_report import Rechecked
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resources import Observation, Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_recorded_id_is_named_and_stays_unresolved(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "instance")
    label = POLICY.prefix + "_" + "a" * 32
    target = Target(ResourceId("vast", "77"), ResourceKind.INSTANCE, label)
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        seen = Observation(target, 1, EMPTY_PINS)
        adopt_manual(db, bound.account, seen, POLICY.prefix)
    found, port = recover(bound, Lookup([exact("77")]))
    (item,) = found.handled
    (check,) = item.rechecks
    assert check.outcome is Rechecked.UNDECIDED
    assert "instance vast:77" in check.named
    assert item.unresolved
    sql = "SELECT status, candidate_id FROM attempt WHERE kind = 'instance'"
    assert rows(bound, sql) == [("unclear", "77")]
    assert port.looked == []
