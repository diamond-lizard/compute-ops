#!/usr/bin/env python3
# Check that a deliberate release is durable, local and tied to the exact attempt.
"""Settlement reads the provider and the operator decides; nothing is mutated."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from operation_support import start
from settle_attempt_support import FakeLookup, Operator, access_to, pending, status
from settle_run_support import run
from state_fixtures import bind, viewed
from state_support import ACCOUNT

from compute_ops.core.settle_attempt import Request
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.locks import writer
from compute_ops.core.state.release_evidence import ReleaseReason, released_label
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from pathlib import Path

EMPTY = ok(json.dumps({"instances": [], "total_instances": 0, "next_token": None}))
NEGATIVE = CompleteNegative()


def writer_free(root: Path) -> None:
    """Prove nobody holds the writer while the operator is being asked."""
    with writer(root):
        pass


def test_negative_listings_release_durably_without_any_mutation(
    tmp_path: Path,
) -> None:
    bound, attempt = pending(tmp_path)
    access, verifier = access_to(bound)
    transport = ScriptedTransport([EMPTY, EMPTY, EMPTY, EMPTY])
    operator = Operator(during=lambda: writer_free(bound.root))
    waiting = instant_waiting(FakeClock())
    request = Request(attempt.attempt_id, operator.confirmation(), waiting)
    settle_vast_attempt(scripted_client(transport), access, request)
    assert (operator.asked, verifier.calls) == (1, 2)
    assert [sent.method for sent in transport.requests] == ["GET"] * 4
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
    with viewed(bound.root) as db:
        kind, label = ResourceKind.INSTANCE, attempt.label
        saved = released_label(db, ACCOUNT.provider, kind, label)
        assert not unresolved(db)
    assert saved is not None
    assert saved.attempt_id == attempt.attempt_id
    assert saved.reason is ReleaseReason.SETTLEMENT


def test_a_rival_release_during_the_prompt_is_not_repeated(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    rival, first = Operator(), FakeLookup([NEGATIVE])

    def rival_settles() -> None:
        run(access, FakeLookup([NEGATIVE]), attempt.attempt_id, rival.confirmation())

    answer = Operator(during=rival_settles).confirmation()
    with pytest.raises(StateError, match="released"):
        run(access, first, attempt.attempt_id, answer)
    assert (rival.asked, len(first.calls)) == (1, 1)
    with viewed(bound.root) as db:
        count = db.execute("SELECT count(*) FROM attempt_release").fetchone()
    assert count == (1,)


def test_a_running_operation_is_not_settled_beneath_it(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    access, _ = access_to(bound)
    lookup = FakeLookup([NEGATIVE])
    with writer(bound.root) as owner:
        attempt = start(owner)
        with pytest.raises(StateError, match="still be running"):
            run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert lookup.calls == []
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCONFIRMED
