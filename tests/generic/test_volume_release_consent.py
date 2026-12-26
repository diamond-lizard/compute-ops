#!/usr/bin/env python3
# Check that only a fresh answer about an unchanged attempt releases a volume.
"""No answer, another account or a changed attempt leaves nothing new released."""

import io
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_waiting import FakeClock, instant_waiting
from settle_attempt_support import Operator, access_to
from state_support import ACCOUNT
from volume_release_support import listing, trial

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.settle_attempt import Request, SettlementDeclinedError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from pathlib import Path

OTHER = VerifiedAccount("vast", "0002:other", 1)


def test_an_answer_of_no_releases_nothing(tmp_path: Path) -> None:
    found = trial(tmp_path)
    found.operator = Operator(reply="no")
    with pytest.raises(SettlementDeclinedError):
        found.release(listing())
    assert len(found.wire.requests) == 1
    assert found.status() is AttemptStatus.UNCLEAR


@pytest.mark.parametrize("advance", [True, False])
def test_without_an_answer_at_a_terminal_nothing_is_read(
    tmp_path: Path, *, advance: bool
) -> None:
    found = trial(tmp_path)
    ask = Confirmation(
        given_in_advance=advance, output=io.StringIO(), input_stream=io.StringIO()
    )
    access, owner = access_to(found.bound)
    request = Request(found.attempt.attempt_id, ask, instant_waiting(FakeClock()))
    with pytest.raises(StateError, match="interactive"):
        settle_vast_attempt(scripted_client(found.wire), access, request)
    assert (found.wire.requests, owner.calls) == ([], 0)
    assert found.status() is AttemptStatus.UNCLEAR


def test_a_changed_account_releases_nothing(tmp_path: Path) -> None:
    found = trial(tmp_path)
    with pytest.raises(StateError, match="binding mismatch"):
        found.release(listing(), proofs=(ACCOUNT, OTHER))
    assert found.status() is AttemptStatus.UNCLEAR


def test_an_attempt_changed_during_the_question_is_refused(tmp_path: Path) -> None:
    found = trial(tmp_path)
    rival = found.rival()
    found.operator = Operator(during=lambda: rival.release(listing(), listing()))
    with pytest.raises(StateError, match="released"):
        found.release(listing())
    assert len(found.wire.requests) == 1
