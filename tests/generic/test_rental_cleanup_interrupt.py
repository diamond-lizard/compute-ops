#!/usr/bin/env python3
# Check interrupted and later failed-rental cleanup keeps its limits, with make pytest.
"""Budgets, proof of the wait and the linked volume survive every restart."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import POLICY
from create_attempt_support import Lookup
from destroy_resume_support import KindPort
from rental_recovery_support import drive, failed, original, resumed, tries
from state_fixtures import viewed

from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Inconclusive,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

LIVE: list[Presence | BaseException] = [Presence.LIVE]


class Killed(BaseException):
    """A hard interruption that no cleanup code may swallow."""


def test_two_restarts_never_refresh_the_original_budget(
    installed_bound: Bound,
) -> None:
    port = KindPort(LIVE, [Killed(), Killed(), Sent(Reply.DELETED)])
    lookup = Lookup([CompleteNegative()])
    with pytest.raises(Killed), failed(installed_bound) as run:
        drive(run, installed_bound, lookup, port, original(run))
    with pytest.raises(Killed), resumed(installed_bound) as run:
        drive(run, installed_bound, lookup, port)
    with resumed(installed_bound) as run:
        result, _ = drive(run, installed_bound, lookup, port)
    assert port.sends == [("volume", "11")] * 3
    assert [t[2] for t in tries(installed_bound)] == ["interrupted"] * 2 + ["deleted"]
    assert [r.status for r in result.results] == [Status.DELETED]
    assert not result.final_negative
    with viewed(installed_bound.root) as db:
        row = db.execute("SELECT count(*), max(max_tries) FROM deletion").fetchone()
    assert tuple(row) == (1, 3)


@pytest.mark.parametrize("inconclusive", [False, True], ids=["none", "inconclusive"])
def test_without_a_complete_original_negative_the_volume_is_kept(
    installed_bound: Bound, *, inconclusive: bool
) -> None:
    port, lookup = KindPort(LIVE), Lookup([CompleteNegative()])
    with failed(installed_bound) as run:
        wait = Unresolved(Inconclusive.FAILED_READ, run.attempt.attempt_id)
        result, _ = drive(
            run, installed_bound, lookup, port, wait if inconclusive else None
        )
        with viewed(installed_bound.root) as db:
            policy = db.execute("SELECT cleanup_policy FROM rental").fetchone()[0]
    assert (port.sends, port.calls, policy) == ([], [], "eligible")
    assert [r.status for r in result.results] == [Status.UNKNOWN]
    assert "kept" in result.results[0].detail
    assert not result.final_negative


def test_a_negative_for_another_attempt_is_refused_before_any_io(
    installed_bound: Bound,
) -> None:
    port, lookup = KindPort(LIVE, [Sent(Reply.DELETED)]), Lookup([CompleteNegative()])
    with failed(installed_bound) as run:
        with viewed(installed_bound.root) as db:
            sql = "SELECT attempt_id FROM attempt WHERE kind = 'volume'"
            (earlier,) = db.execute(sql).fetchone()
        with pytest.raises(StateError, match="does not cover"):
            drive(run, installed_bound, lookup, port, original(run, earlier))
    assert (port.sends, port.calls, lookup.calls) == ([], [], [])
    assert tries(installed_bound) == []


def test_a_rental_without_a_volume_needs_no_deletion_to_finish_negative(
    installed_bound: Bound,
) -> None:
    port, lookup = KindPort(LIVE), Lookup([CompleteNegative()])
    with failed(installed_bound, POLICY) as run:
        result, _ = drive(run, installed_bound, lookup, port, original(run))
    assert (port.sends, port.calls, result.results) == ([], [], ())
    assert (result.final_negative, len(lookup.calls)) == (True, 1)
