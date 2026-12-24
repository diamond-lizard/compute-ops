#!/usr/bin/env python3
# Check an explicit destroy during restoration recovery needs an interactive answer.
"""An interactive answer is audited and renewed; restored instructions never resume."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LIVE, deletes
from destroy_ledger import deletions, try_outcomes, try_replies
from destroy_records import instance
from destroy_recovery_support import destroy_interactively, restore, restored_site
from destroy_support import site
from fake_transport import ScriptedTransport
from operation_support import decision
from recovery_execution_support import actions, approve
from recovery_permissions_support import Answers, gated, interrupted
from resource_fixtures import live
from state_fixtures import viewed

from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operations import begin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_an_interactive_destroy_succeeds_and_is_audited(tmp_path: Path) -> None:
    place, _ = restored_site(tmp_path)
    destroy_interactively(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    assert deletions(place) == (("instance", "9", "deleted"),)
    steps = ["authorize", "charge", "outcome", "outcome", "dispose"]
    assert actions(place.bound.root) == steps


def test_a_pending_deletion_is_resumed_only_after_its_consent_is_renewed(
    tmp_path: Path,
) -> None:
    place, recorded = restored_site(tmp_path)
    with writer(place.bound.root) as owner:
        approve(owner, live(recorded))
    destroy_interactively(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    assert deletions(place) == (("instance", "9", "deleted"),)
    steps = ["authorize", "reauthorize", "charge", "outcome", "outcome", "dispose"]
    assert actions(place.bound.root) == steps


def test_one_repeat_reconciles_an_interrupted_try_within_the_original_budget(
    tmp_path: Path,
) -> None:
    place, recorded = restored_site(tmp_path)
    interrupted(place, recorded)
    operator, transport = Answers(), ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_interactively(place, transport, operator.plan(place))
    assert "1 of 2 tries used, 1 remaining" in operator.shown.getvalue()
    assert "interrupted before its outcome was known" in operator.shown.getvalue()
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    assert try_outcomes(place) == ("uncertain", "uncertain")
    assert try_replies(place) == ("interrupted", "deleted")
    steps = ["authorize", "charge", "outcome", "reauthorize", "charge", "outcome"]
    assert actions(place.bound.root) == [*steps, "outcome", "dispose"]


def test_a_last_try_in_flight_ends_the_deletion_and_only_a_new_answer_goes_on(
    tmp_path: Path,
) -> None:
    place, recorded = restored_site(tmp_path)
    interrupted(place, recorded, last=True)
    first = ScriptedTransport([LIVE])
    with pytest.raises(StateError, match="budget is spent"):
        destroy_interactively(place, first, Answers().plan(place))
    assert deletes(first.requests) == []
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert try_outcomes(place) == ("refused", "uncertain")
    again = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_interactively(place, again)
    assert deletes(again.requests) == ["/api/v0/instances/9/"]
    assert {row[2] for row in deletions(place)} == {"deleted", "exhausted"}
    assert gated(place)


def test_a_restored_instruction_is_never_resumed_only_a_new_one_is_made(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    consent = Consent(live(instance(place)), DeleteBudget(2, 30), confirmed=True)
    with writer(place.bound.root) as owner:
        begin(owner, decision(owner, 101), consent)
    restore(place)
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_interactively(place, transport)
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    sql = "SELECT outcome, retired_at IS NOT NULL FROM deletion ORDER BY authorized_at"
    with viewed(place.bound.root) as db:
        assert db.execute(sql).fetchall() == [("pending", 1), ("deleted", 0)]
    steps = ["authorize", "charge", "outcome", "outcome", "dispose"]
    assert actions(place.bound.root) == steps
