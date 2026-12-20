#!/usr/bin/env python3
# Check the exact scope of normal create and deletion gaps with make pytest.
"""Execution explains neither a foreign identity nor another operation's issues."""

from dataclasses import replace
from typing import TYPE_CHECKING

from deletion_support import LIVE
from handoff_support import exhausted, explicit
from installation_support import install
from observation_support import only
from operation_support import decision, destroy, start
from state_support import ACCOUNT

from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.snapshot_bracket import bracket
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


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
