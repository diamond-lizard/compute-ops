#!/usr/bin/env python3
# Check settlement against changed accounts, contention and restoration recovery.
"""Only a verified, unchanged target is released, and recovery stays pending."""

from typing import TYPE_CHECKING

import pytest
from fake_waiting import FakeClock, instant_waiting
from held_writer import held_by_child
from installation_support import restore_copy
from returned_listing_support import Listing
from settle_attempt_support import FakeLookup, Operator, access_to, pending, status
from settle_run_support import run
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.settle_attempt import Request, settle_attempt
from compute_ops.core.settlement_session import Session
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.locks import WriterBusyError
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path

OTHER = VerifiedAccount("vast", "0002:other", 1)
NEGATIVE = CompleteNegative()
# proofs in order, the lookup's provider, the refusal and the lookups reached
CASES = [
    ((None,), "vast", "could not be shown", 0),
    ((OTHER,), "vast", "binding mismatch", 0),
    ((ACCOUNT,), "another", "No paired", 0),
    ((ACCOUNT, OTHER), "vast", "binding mismatch", 1),
    ((ACCOUNT, None), "vast", "could not be shown", 1),
]


@pytest.mark.parametrize("case", CASES)
def test_an_unverified_or_changed_account_never_releases(
    tmp_path: Path, case: tuple[tuple[VerifiedAccount | None, ...], str, str, int]
) -> None:
    proofs, provider, refusal, reached = case
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound, *proofs)
    lookup = FakeLookup([NEGATIVE], provider)
    with pytest.raises(StateError, match=refusal):
        run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert len(lookup.calls) == reached
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_contention_is_bounded_and_leaves_the_attempt_unsettled(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    clock, lookup = FakeClock(), FakeLookup([NEGATIVE])
    waiting = instant_waiting(clock, timeout=25)
    request = Request(attempt.attempt_id, Operator().confirmation(), waiting)
    session = Session(access, lookup, Listing())
    with held_by_child(bound.root), pytest.raises(WriterBusyError, match="settlement"):
        settle_attempt(access.root, lambda _: session, request)
    assert (clock.slept, len(lookup.calls)) == ([10, 10, 5], 1)
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_an_installation_change_during_the_prompt_is_refused(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    root = bound.root
    answer = Operator(
        during=lambda: restore_copy(root, local_evidence(root).observed)
    ).confirmation()
    with pytest.raises(StateError, match="changed"):
        run(access, FakeLookup([NEGATIVE]), attempt.attempt_id, answer)
    assert status(root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_a_restored_attempt_release_is_audited_and_recovery_stays_pending(
    tmp_path: Path,
) -> None:
    bound, attempt = pending(tmp_path, volume=True)
    restore_copy(bound.root, local_evidence(bound.root).observed)
    access, _ = access_to(bound)
    lookup = FakeLookup([NEGATIVE])
    run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert lookup.calls[0] == (ResourceKind.VOLUME, attempt.label)
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
    with viewed(bound.root) as db:
        actions = db.execute("SELECT action, attempt_id, op_id FROM restoration_action")
        assert actions.fetchall() == [("release", attempt.attempt_id, attempt.op_id)]
        assert pending_recovery(db) is not None
