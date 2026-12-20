#!/usr/bin/env python3
# Verify interrupted recovery deletion authority with make pytest.
"""Reopening the original lock is not a new interactive decision."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import DISK, LIVE
from installation_support import install
from operation_support import decision
from recovery_execution_support import actions, approve, read, refused, restored

from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget, TargetCheck
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.operation_write import renew_consent
from compute_ops.core.state.operations import begin, resume
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("target", [LIVE, DISK])
@pytest.mark.parametrize("after_refusal", [False, True])
def test_resumed_recovery_needs_consent_even_without_an_interrupted_try(
    tmp_path: Path,
    target: TargetCheck,
    *,
    after_refusal: bool,
) -> None:
    restored(tmp_path)
    with writer(tmp_path) as first:
        initial, live = approve(first, target)
        intent = refused(first, initial, live) if after_refusal else initial
    prior = actions(tmp_path)
    with writer(tmp_path) as second:
        preview = decision(second, 104)
        resume(second, preview, intent.op_id)
        with pytest.raises(StateError, match="fresh interactive"):
            debit(second, preview, intent, live)
        assert decision(second, 105).expected == preview.expected
        assert read(tmp_path, intent) == intent
        assert actions(tmp_path) == prior
    fresh = replace(target, interactive_at=preview.expected)
    with writer(tmp_path) as third:
        resume(third, preview, intent.op_id)
        renew_consent(third, decision(third, 106), intent, fresh)
        charged = debit(third, decision(third, 107), intent, fresh)
        assert charged.ordinal == intent.spent + 1
        assert charged.delete_id == initial.delete_id
    assert actions(tmp_path) == [*prior, "reauthorize", "charge"]
    assert read(tmp_path, intent).remaining == intent.remaining - 1


@pytest.mark.parametrize("target", [LIVE, DISK])
def test_uninterrupted_recovery_reuses_the_current_approval(
    tmp_path: Path,
    target: TargetCheck,
) -> None:
    restored(tmp_path)
    with writer(tmp_path) as owner:
        initial, live = approve(owner, target)
        intent = refused(owner, initial, live)
        charged = debit(owner, decision(owner, 104), intent, live)
        assert charged.ordinal == 2
    assert read(tmp_path, initial).remaining == 0
    assert actions(tmp_path) == ["authorize", "charge", "outcome", "charge"]


@pytest.mark.parametrize("target", [LIVE, DISK])
@pytest.mark.parametrize("after_refusal", [False, True])
def test_ordinary_consent_still_survives_interruption(
    tmp_path: Path,
    target: TargetCheck,
    *,
    after_refusal: bool,
) -> None:
    install(tmp_path)
    with writer(tmp_path) as first:
        request = Consent(target, DeleteBudget(2, 30), confirmed=True)
        initial = begin(first, decision(first, 101), request)
        assert isinstance(initial, Deletion)
        intent = refused(first, initial, target) if after_refusal else initial
    with writer(tmp_path) as second:
        resume(second, decision(second, 104), intent.op_id)
        charged = debit(second, decision(second, 105), intent, target)
        assert charged.ordinal == intent.spent + 1
    assert read(tmp_path, intent).remaining == intent.remaining - 1
    assert not actions(tmp_path)
