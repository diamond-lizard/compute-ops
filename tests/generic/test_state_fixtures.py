#!/usr/bin/env python3
# Prove the installation builder publishes real, reopenable bound state.
"""The owner is verified once, by script; a refusal publishes nothing."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_fixtures import ScriptedOwner, bind, viewed
from state_support import ACCOUNT

from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.layout_entries import GUARD, WRITER
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path


def test_bind_publishes_a_verified_installation_at_the_given_root(
    tmp_path: Path,
) -> None:
    verify = ScriptedOwner()
    bound = bind(tmp_path, verify)
    assert (verify.calls, bound.root, bound.account) == (1, tmp_path / "state", ACCOUNT)
    seen = local_evidence(bound.root)
    assert seen.observed == bound.first
    assert seen.bindings == ((ACCOUNT.provider, ACCOUNT.account_id),)
    with viewed(bound.root) as db:
        assert stamp(db) == bound.first
        assert account_id(db, ACCOUNT.provider) == ACCOUNT.account_id


def test_reopening_in_a_fresh_writer_keeps_the_same_installation(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    rotated = replace(ACCOUNT, verified_at=ACCOUNT.verified_at + 1)
    again = bind(tmp_path, ScriptedOwner((rotated,)))
    assert again.first == bound.first
    with writer(bound.root):
        assert local_evidence(bound.root).observed == bound.first


def test_an_unavailable_owner_publishes_nothing(tmp_path: Path) -> None:
    with pytest.raises(StateError, match="could not be shown"):
        bind(tmp_path, ScriptedOwner((None,)))
    assert {p.name for p in (tmp_path / "state").iterdir()} == {WRITER, GUARD}
