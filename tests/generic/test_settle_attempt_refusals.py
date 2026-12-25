#!/usr/bin/env python3
# Check every way a settlement refuses before any durable record changes.
"""A live match, an unproved absence or a missing answer never releases."""

import io
import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from settle_attempt_support import FakeLookup, Operator, access_to, pending, status
from settle_run_support import run

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.settle_attempt import Request, SettlementDeclinedError
from compute_ops.core.settlement_refusals import LiveMatchError, UnverifiedAbsenceError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from pathlib import Path

NEGATIVE = CompleteNegative()
FOUND = ExactMatch(ResourceId("vast", "42"))
ADVANCE = Confirmation(given_in_advance=True, output=io.StringIO())
SILENT = Confirmation(output=io.StringIO(), input_stream=io.StringIO())
# confirmation, the refusal, its message and the lookups reached before it
ASKS = [
    (Operator(reply="no").confirmation(), SettlementDeclinedError, "confirmed", 1),
    (ADVANCE, StateError, "interactive", 0),
    (SILENT, StateError, "interactive", 0),
]
# invalid syntax, then valid syntax naming no stored attempt, in either case
IDS = ["", "x" * 32, "a" * 31, "a" * 33, "a" * 31 + "g", "a" * 32, "A" * 32]


@pytest.mark.parametrize("early", [True, False])
@pytest.mark.parametrize("why", [*Inconclusive, FOUND])
def test_a_live_match_or_unproved_absence_never_releases(
    tmp_path: Path, why: Inconclusive | ExactMatch[ResourceId], *, early: bool
) -> None:
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    lookup, operator = FakeLookup([why] if early else [NEGATIVE, why]), Operator()
    refusal = LiveMatchError if why is FOUND else UnverifiedAbsenceError
    with pytest.raises(refusal, match=r"vast:42|labelled"):
        run(access, lookup, attempt.attempt_id, operator.confirmation())
    assert (operator.asked, len(lookup.calls)) == ((0, 1) if early else (1, 2))
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


@pytest.mark.parametrize("listing", [{"volumes": []}, {"volumes": [{"id": 1}]}])
def test_vast_volume_listings_never_prove_absence(
    tmp_path: Path, listing: dict[str, object]
) -> None:
    bound, attempt = pending(tmp_path, volume=True)
    access, _ = access_to(bound)
    transport = ScriptedTransport([ok(json.dumps(listing))])
    operator, waiting = Operator(), instant_waiting(FakeClock())
    request = Request(attempt.attempt_id, operator.confirmation(), waiting)
    with pytest.raises(UnverifiedAbsenceError, match="console"):
        settle_vast_attempt(scripted_client(transport), access, request)
    assert (operator.asked, len(transport.requests)) == (0, 1)
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


@pytest.mark.parametrize("case", ASKS)
def test_a_declined_advance_or_unattended_answer_never_releases(
    tmp_path: Path, case: tuple[Confirmation, type[Exception], str, int]
) -> None:
    ask, refusal, message, reached = case
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([NEGATIVE])
    with pytest.raises(refusal, match=message):
        run(access, lookup, attempt.attempt_id, ask)
    assert len(lookup.calls) == reached
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


@pytest.mark.parametrize("text", IDS)
def test_an_invalid_or_unknown_attempt_id_reaches_neither_verifier_nor_lookup(
    tmp_path: Path, text: str
) -> None:
    bound, _ = pending(tmp_path)
    access, verifier = access_to(bound)
    lookup = FakeLookup([NEGATIVE])
    with pytest.raises(StateError, match=r"attempt ID|Unknown"):
        run(access, lookup, text, Operator().confirmation())
    assert (lookup.calls, verifier.calls) == ([], 0)
