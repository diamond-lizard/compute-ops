#!/usr/bin/env python3
# Check the exact scope of normal create and deletion gaps with make pytest.
"""Execution explains neither a foreign identity nor another operation's issues."""

from dataclasses import replace
from pathlib import Path

from deletion_support import LIVE
from handoff_support import exhausted, explicit
from installation_support import install
from observation_support import advance, only
from operation_support import decision, destroy, start
from state_support import ACCOUNT

from vast_engine.identity import ResourceKind
from vast_engine.state.deletion_types import DeleteOutcome
from vast_engine.state.locks import writer
from vast_engine.state.operation_handoff import debit
from vast_engine.state.operation_probe import Liveness
from vast_engine.state.snapshot_bracket import bracket
from vast_engine.state.snapshots import observe


def test_create_requires_exact_active_label_kind_and_provider(tmp_path: Path) -> None:
    install(tmp_path)
    identity, kind = LIVE.identity, LIVE.kind
    with writer(tmp_path) as owner:
        attempt = start(owner)
        facts, label = bracket(tmp_path, lambda _: attempt.label)
        (item,) = facts.operations
        assert item.work.attempts == (attempt,)
        assert item.work.outcome.provider == ACCOUNT.provider
        assert item.creating(identity, kind, label)
        assert not item.creating(identity, kind, label + "x")
        assert not item.creating(identity, ResourceKind.VOLUME, label)
        foreign = replace(identity, provider="other")
        assert not item.creating(foreign, kind, label)
    assert not only(tmp_path).creating(identity, kind, label)


def test_deletion_only_explains_its_own_in_flight_target(tmp_path: Path) -> None:
    install(tmp_path)
    identity, kind = LIVE.identity, LIVE.kind
    with writer(tmp_path) as owner:
        intent = destroy(owner)
        assert not only(tmp_path).deleting(identity, kind)
        debit(owner, decision(owner, 11), intent, LIVE)
        item = only(tmp_path)
        assert item.deleting(identity, kind)
        assert not item.deleting(identity, ResourceKind.VOLUME)
        assert not item.deleting(replace(identity, native_id="99"), kind)
    assert not only(tmp_path).deleting(identity, kind)


def test_separate_active_destroy_preserves_exhaustion(tmp_path: Path) -> None:
    prior = exhausted(tmp_path)
    with writer(tmp_path) as owner:
        current, _ = explicit(owner)
        items = {item.work.outcome.op_id: item for item in observe(tmp_path).operations}
        active = items[current.op_id]
        failed = items[prior.op_id]
        assert active.liveness is Liveness.ACTIVE
        assert failed.liveness is Liveness.TERMINAL
        (spent,) = failed.work.deletions
        assert spent.outcome is DeleteOutcome.EXHAUSTED
        assert spent.remaining == 0
        assert not failed.deleting(LIVE.identity, LIVE.kind)


def test_pending_pin_is_not_settled_readiness(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        key = advance(owner, "ssh")
        facts = observe(tmp_path, (1,))
        (pin,) = facts.records
        assert pin.pending is not None
        assert pin.recorded is None
        (item,) = facts.operations
        assert item.work.outcome.op_id == key
        assert item.work.startup is not None
        assert item.work.startup.instance == LIVE.identity
        assert not item.work.startup.ready
        assert pin.pending.request.attempt_id == item.work.startup.attempt_id


def test_durable_success_wins_even_before_lock_closes(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        advance(owner, "successful")
        facts = observe(tmp_path, (1,))
        (item,) = facts.operations
        assert item.liveness is Liveness.TERMINAL
        assert item.work.outcome.disposition == "successful"
        assert item.work.startup is not None
        assert item.work.startup.ready
        assert facts.records[0].recorded is not None
        assert facts.records[0].pending is None
