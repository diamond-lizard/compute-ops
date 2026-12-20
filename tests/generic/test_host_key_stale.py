#!/usr/bin/env python3
# Refuse a replacement whose facts moved while the operator was answering.
"""The answer is given with no writer held, so every fact is proven again."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import instance_at
from checked_support import ACCOUNT
from host_key_approval import Approval
from host_key_scene import NEW, OLD, line, scene
from host_key_state import frozen, refused, trusts
from pin_support import slot_file
from retrieval_support import INSTANCE_ANSWER
from state_fixtures import committed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.host_key_replacement import replace_host_key

if TYPE_CHECKING:
    from pathlib import Path


def test_another_account_after_the_answer_is_refused(tmp_path: Path) -> None:
    other = VerifiedAccount("vast", "8", 1)
    this = scene(tmp_path, accounts=(ACCOUNT, other))
    refused(this, match="provider account changed")
    assert trusts(this, OLD)


def test_another_endpoint_after_the_answer_is_refused(tmp_path: Path) -> None:
    moved = instance_at("other", 22)
    this = scene(tmp_path, replies=(INSTANCE_ANSWER, moved))
    refused(this, match="provider endpoint changed")
    assert trusts(this, OLD)


def test_another_observed_key_after_the_answer_is_refused(tmp_path: Path) -> None:
    this = scene(tmp_path, observed=(line("second"), line("third")))
    refused(this, match="not provably")
    assert trusts(this, OLD)


def test_a_record_changed_during_the_answer_is_refused_and_kept(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    seen = []

    def intrude() -> None:
        with writer(this.root) as owner, committed(owner, ACCOUNT) as db:
            db.execute("UPDATE host_key SET recorded_at = recorded_at + 1")
        seen.append(frozen(this))

    approval = Approval(during=intrude)
    with pytest.raises(StateError, match="changed since it was shown"):
        replace_host_key(this.access, this.request(), approval.confirmation())
    assert frozen(this) == seen[0]
    assert trusts(this, OLD)
    assert not trusts(this, NEW)


def test_a_slot_file_rewritten_during_the_answer_is_refused_and_kept(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    seen = []

    def intrude() -> None:
        slot_file(this.root).write_bytes(b"[proxy]:100 ssh-ed25519 first \n")
        seen.append(frozen(this))

    approval = Approval(during=intrude)
    with pytest.raises(StateError, match="changed since it was shown"):
        replace_host_key(this.access, this.request(), approval.confirmation())
    assert frozen(this) == seen[0]
    assert trusts(this, OLD)
    assert not trusts(this, NEW)
