#!/usr/bin/env python3
# Check every way a settlement refuses before any durable record changes.
"""A live match, an unproved absence or a missing answer never releases."""

import io
import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from settle_attempt_support import FakeLookup, Operator, access_to, pending, status
from settle_run_support import run

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.settle_attempt import SettlementDeclinedError
from compute_ops.core.settlement_refusals import LiveMatchError, UnverifiedAbsenceError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.vast.create_attempt_lookup import VastAttemptLookup
from compute_ops.providers.vast.settle_flow import VastLookup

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


@pytest.mark.parametrize(
    "listing",
    [{"volumes": [], "next_token": "more"}, {"volumes": [{"id": 1}]}],
)
def test_a_doubtful_or_unnamed_volume_listing_is_no_negative(
    listing: dict[str, object],
) -> None:
    client = scripted_client(ScriptedTransport([ok(json.dumps(listing))] * 2))
    automatic = VastAttemptLookup(client).observe(ResourceKind.VOLUME, "wanted")
    settling = VastLookup(client).observe(ResourceKind.VOLUME, "wanted")
    for found in (automatic, settling):
        assert isinstance(found, Inconclusive | Unlabelled)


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
