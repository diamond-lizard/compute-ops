#!/usr/bin/env python3
# Check that a standing candidate blocks both release paths, with make pytest.
"""A live or unreadable candidate refuses at the first check and under the lock."""

from typing import TYPE_CHECKING

import pytest
from candidate_release_support import NONE, STANDING, with_candidate
from settle_attempt_support import FakeLookup, Operator, access_to, run, status

from compute_ops.core.settlement_refusals import CandidateStandsError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from pathlib import Path

    from candidate_support import Held


@pytest.mark.parametrize("early", [True, False])
@pytest.mark.parametrize("held", STANDING)
def test_forget_refuses_a_standing_candidate(
    tmp_path: Path, held: Held, *, early: bool
) -> None:
    bound, attempt = with_candidate(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([NONE], held=[held] if early else [NONE, held])
    operator = Operator()
    pattern = r"instance vast:77 (is|could)"
    with pytest.raises(CandidateStandsError, match=pattern) as caught:
        run(access, lookup, attempt.attempt_id, operator.confirmation())
    assert f"give it the exact label {attempt.label}" in str(caught.value)
    assert (operator.asked, len(lookup.reads)) == ((0, 1) if early else (1, 2))
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_forget_refuses_a_candidate_with_the_attempts_label(tmp_path: Path) -> None:
    bound, attempt = with_candidate(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([NONE], held=[ExactMatch(attempt.label)])
    with pytest.raises(CandidateStandsError, match="with this attempt's label"):
        run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_forget_releases_when_the_candidate_is_absent(tmp_path: Path) -> None:
    bound, attempt = with_candidate(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([NONE])
    run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert [read[1] for read in lookup.reads] == ["77", "77"]
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED


def test_forget_names_the_candidate_and_another_match(tmp_path: Path) -> None:
    bound, attempt = with_candidate(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([ExactMatch(ResourceId("vast", "99"))])
    with pytest.raises(CandidateStandsError, match=r"vast:77 .*vast:99"):
        run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR
