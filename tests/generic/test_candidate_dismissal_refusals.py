#!/usr/bin/env python3
# Check when no dismissal is offered at all, with make pytest.
"""Advance consent, no terminal and the attempt's own label release nothing."""

import io
from typing import TYPE_CHECKING

import pytest
from candidate_dismissal_support import FOREIGN, case
from fake_terminal import FakeTerminal
from settle_attempt_support import access_to
from settle_run_support import run

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.settlement_refusals import CandidateStandsError, LiveMatchError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("advance", [True, False])
def test_advance_consent_or_no_terminal_reads_and_releases_nothing(
    tmp_path: Path, *, advance: bool
) -> None:
    at = case(tmp_path)
    at.script([FOREIGN])
    stream = FakeTerminal() if advance else io.StringIO()
    ask = Confirmation(given_in_advance=advance, output=at.out, input_stream=stream)
    access, _ = access_to(at.bound)
    with pytest.raises(StateError, match="interactive"):
        run(access, at.lookup, at.attempt.attempt_id, ask)
    assert (at.lookup.calls, at.status()) == ([], AttemptStatus.UNCLEAR)


@pytest.mark.parametrize("by_listing", [True, False])
def test_the_attempts_own_label_is_never_dismissable(
    tmp_path: Path, *, by_listing: bool
) -> None:
    at = case(tmp_path)
    if by_listing:
        at.script([FOREIGN], [ExactMatch(ResourceId("vast", "77"))])
        refusal: type[Exception] = LiveMatchError
    else:
        at.script([ExactMatch(at.attempt.label)], [CompleteNegative()])
        refusal = CandidateStandsError
    with pytest.raises(refusal):
        at.forget()
    assert (at.operator.asked, at.status()) == (0, AttemptStatus.UNCLEAR)
