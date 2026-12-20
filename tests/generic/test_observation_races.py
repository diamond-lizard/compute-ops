#!/usr/bin/env python3
# Force commits between the shared probe and the next transaction with make pytest.
"""Return fresh durable outcomes or refuse the join, never recycle a stale probe."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from observation_race_support import change_stage, finish, identify, race
from observation_support import only
from operation_support import decision, destroy, start, update

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshot_bracket import bracket
from compute_ops.core.state.snapshots import ReportEvidence, observe

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("transfer", [False, True])
def test_completion_supersedes_a_busy_probe(
    tmp_path: Path,
    *,
    transfer: bool,
) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        complete = partial(finish, owner, sent, transfer=transfer)
        facts = race(tmp_path, complete)
    if transfer:
        assert not facts.operations
        (outcome,) = facts.archived
    else:
        (item,) = facts.operations
        assert item.liveness is Liveness.TERMINAL
        outcome = item.work.outcome
    assert (outcome.op_id, outcome.disposition) == (sent.op_id, "failed")


@pytest.mark.parametrize("churn", [False, True])
def test_refresh_is_bounded(tmp_path: Path, *, churn: bool) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        change = partial(change_stage, owner, sent)
        if not churn:
            (item,) = race(tmp_path, change).operations
            assert item.work.outcome.stage == "lookup"
            assert item.liveness is Liveness.ACTIVE
            return
        with pytest.raises(StateError, match="kept changing"):
            race(tmp_path, change, partial(identify, owner, sent))


def test_resume_during_inventory_invalidates_idle_probe(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as first:
        key = start(first).op_id
    with writer(tmp_path) as second:
        choice = decision(second, 2)

        def inventory(before: ReportEvidence) -> str:
            (idle,) = before.operations
            assert idle.liveness is Liveness.INACTIVE
            resume(second, choice, key)
            return "obsolete inventory"

        with pytest.raises(StateError, match="refresh"):
            bracket(tmp_path, inventory)
        assert only(tmp_path).liveness is Liveness.ACTIVE
        assert decision(second, 3).expected == choice.expected


def test_another_operation_cannot_hide_a_stopped_rental(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        old = start(owner)
    with writer(tmp_path) as owner:
        new = destroy(owner)
        items = {i.work.outcome.op_id: i.liveness for i in observe(tmp_path).operations}
        assert items == {old.op_id: Liveness.INACTIVE, new.op_id: Liveness.ACTIVE}


def test_duplicate_outcome_cannot_establish_completion(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        start(owner)
        with update(owner) as db:
            db.execute("INSERT INTO history_operation SELECT 2, o.* FROM operation o")
    with pytest.raises(StateError, match="Conflicting"):
        observe(tmp_path)
