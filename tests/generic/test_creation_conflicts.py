#!/usr/bin/env python3
# Check conflicting creation evidence across transactions with make pytest.
"""A conflicting result is evidence, not authority to adopt a different resource."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import (
    EMPTY_PINS,
    FRESH,
    INSTANCE,
    POLICY,
    VOLUME,
    identified,
    prepared,
)
from state_support import ACCOUNT, SECOND, new_id, observed, staged

from vast_engine.identity import ResourceId
from vast_engine.state.attempts import AttemptStatus, read_attempt
from vast_engine.state.cleanup_state import cleanup_state
from vast_engine.state.confirmation import record_result
from vast_engine.state.creation_result import adopt_manual
from vast_engine.state.database import change, snapshot
from vast_engine.state.dispatch import start_rental
from vast_engine.state.resources import Observation, Provenance, Target, recorded
from vast_engine.state.schema import StateError
from vast_engine.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.rental import Rental
    from vast_engine.state.terms import Quote


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_recorded_identity_blocks_contradictory_recovery(
    tmp_path: Path,
    policy: Rental,
    quote: Quote,
) -> None:
    path, owner, first = staged(tmp_path)
    key = ResourceId(ACCOUNT.provider, "0009")
    target = Target(key, quote.kind, policy.prefix + "_" + "a" * 32)
    with change(path, owner, first, ACCOUNT) as db:
        evidence = Observation(target, 1, EMPTY_PINS)
        prior = adopt_manual(db, ACCOUNT, evidence, policy.prefix)
    with change(path, owner, observed(path), ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 2)
    result = identified(sent, key.native_id, 3)
    with pytest.raises(StateError, match="already recorded"):
        record_result(path, owner, observed(path), ACCOUNT, result)
    after = observed(path)
    with pytest.raises(StateError, match="already recorded"):
        record_result(path, owner, after, ACCOUNT, result)
    other = replace(identified(sent, "9", 4), provenance=Provenance.RECOVERED)
    with pytest.raises(StateError, match="conflicts"):
        record_result(path, owner, after, ACCOUNT, other)
    assert observed(path) == after
    with snapshot(path) as db:
        stored = read_attempt(db, sent.attempt_id)
        assert stored.status is AttemptStatus.UNCLEAR
        assert stored.candidate_id == key.native_id
        assert stored.result_id is None
        assert stored.quote == quote
        assert unresolved(db) == (sent.attempt_id,)
        assert recorded(db, key, quote.kind) == prior
        assert recorded(db, other.observation.target.identity, quote.kind) is None
        assert cleanup_state(db, sent.op_id).first is None
        assert not db.execute("SELECT 1 FROM readiness").fetchall()


def test_invalid_evidence_never_becomes_a_candidate(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    before = observed(path)
    result = identified(sent, "unverified", 2)
    with pytest.raises(StateError, match="verified provider"):
        record_result(path, owner, before, SECOND, result)
    observation = result.observation
    wrong = replace(observation, target=replace(observation.target, label="unrelated"))
    with pytest.raises(StateError, match="conflicts"):
        record_result(path, owner, before, ACCOUNT, replace(result, observation=wrong))
    assert observed(path) == before
    with snapshot(path) as db:
        assert read_attempt(db, sent.attempt_id) == sent
