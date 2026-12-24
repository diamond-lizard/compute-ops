#!/usr/bin/env python3
# Check what a dismissal keeps and what it stops blocking, with make pytest.
"""The new volume and the candidate ID stay; the attempt no longer blocks."""

from typing import TYPE_CHECKING

import pytest
from candidate_claim_support import archive_operation, stored
from candidate_dismissal_support import FOREIGN, Case, case
from candidate_release_support import NONE, STANDING
from create_attempt_support import Lookup
from installation_support import restore_copy
from recovery_execution_support import actions
from rental_fixtures import running
from rental_later_recovery_support import recover
from rental_recovery_support import failed
from retry_quit_support import Scene, untouched
from settle_attempt_support import FakeLookup, Operator
from state_fixtures import viewed
from test_candidate_retry_quit import cleaned

from compute_ops.core.settlement_refusals import CandidateStandsError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.unresolved_attempts import unresolved

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from candidate_support import Held
    from state_fixtures import Bound

SETTLED = (
    "SELECT r.cleanup_policy, r.volume_cleanup, o.disposition "
    "FROM rental r JOIN operation o USING (op_id)"
)


def test_the_new_volume_is_kept_and_named(installed_bound: Bound) -> None:
    with failed(installed_bound) as rental:
        rental.unclear("77")
    at = Case(installed_bound, rental.attempt)
    at.script([FOREIGN])
    at.forget()
    found, port = recover(installed_bound, Lookup([NONE]))
    assert (found.handled, port.looked) == ((), [])
    command = "compute-ops destroy-volume vast:11"
    assert at.out.getvalue().count(command) == 2
    assert at.status() is AttemptStatus.RELEASED
    with viewed(installed_bound.root) as db:
        assert db.execute(SETTLED).fetchone() == ("settled", "settled", "failed")
        query = "SELECT gone_at FROM attempt WHERE kind = 'volume'"
        assert db.execute(query).fetchone() == (None,)


def test_the_id_survives_archiving_and_a_new_rental_is_admitted(
    tmp_path: Path,
) -> None:
    at = case(tmp_path)
    at.script([FOREIGN])
    at.forget()
    with viewed(at.bound.root) as db:
        assert unresolved(db) == ()
    archive_operation(at.bound.root, at.attempt.op_id)
    with viewed(at.bound.root) as db:
        kept = db.execute("SELECT candidate_id, status FROM history_attempt")
        assert kept.fetchall() == [("77", "released")]
    with running(at.bound) as run:
        assert run.attempt.attempt_id != at.attempt.attempt_id


def test_a_dismissal_under_recovery_is_audited(tmp_path: Path) -> None:
    at = case(tmp_path)
    restore_copy(at.bound.root, local_evidence(at.bound.root).observed)
    at.script([FOREIGN], [NONE])
    at.forget()
    assert actions(at.bound.root) == ["release"]
    assert stored(at.bound.root, at.attempt.attempt_id).candidate_id == "77"


@pytest.mark.parametrize("held", STANDING)
def test_the_retry_question_names_the_command_and_dismisses_nothing(
    installed_bound: Bound, held: Held
) -> None:
    ticket = cleaned(installed_bound, NONE)
    assert ticket is not None
    asked = Operator("retry")
    scene = Scene(installed_bound, ticket, FakeLookup([NONE], held=[held]), asked)
    with pytest.raises(CandidateStandsError) as caught:
        scene.decide()
    assert f"forget --rental-attempt {ticket.attempt_id}" in str(caught.value)
    assert (asked.asked, untouched(installed_bound, ticket)) == (1, True)
