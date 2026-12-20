#!/usr/bin/env python3
# Check observations across network and prompt boundaries with make pytest.
"""No equal counter, provider or familiar pin slot identifies an installation."""

import hashlib
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install, restore_copy
from simulated_installation import simulated_install
from state_support import ACCOUNT, SECOND

from compute_ops.core.state.database import change
from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshot_bracket import bracket
from compute_ops.core.state.snapshots import LocalEvidence, local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def test_inventory_cannot_mix_installations(tmp_path: Path) -> None:
    first = install(tmp_path)
    other = replace(ACCOUNT, account_id="other")

    def inventory(before: LocalEvidence) -> str:
        assert before.observed == first
        assert before.bindings == ((ACCOUNT.provider, ACCOUNT.account_id),)
        assert before.pins == ((1, hashlib.sha256(b"first").digest()), (2, None))
        latest = simulated_install(tmp_path, other, b"second")
        assert latest.revision == first.revision
        return "old inventory"

    with pytest.raises(StateError, match="refresh"):
        bracket(tmp_path, inventory, slots=(1, 2))
    current = local_evidence(tmp_path, (1, 2))
    assert current.bindings == ((other.provider, other.account_id),)
    assert current.pins == ((1, hashlib.sha256(b"second").digest()), (2, None))


def test_equal_revision_and_account_do_not_rescue_stale_consent(tmp_path: Path) -> None:
    previous = install(tmp_path)
    with writer(tmp_path):
        preview = local_evidence(tmp_path, (1,))
    current = restore_copy(tmp_path, previous)
    assert previous.revision == current.revision
    assert previous.installation_id != current.installation_id
    with (
        writer(tmp_path) as owner,
        installation(tmp_path, owner) as tree,
        pytest.raises(StateError, match="Stale"),
        change(tree.path, tree, preview.observed, SECOND),
    ):
        pytest.fail("old consent mutated the replacement")
    assert local_evidence(tmp_path).bindings == preview.bindings


def test_changed_pin_without_a_revision_is_not_reusable(tmp_path: Path) -> None:
    first = install(tmp_path)

    def update_pin(_: LocalEvidence) -> None:
        with writer(tmp_path) as owner, installation_guard(tmp_path, exclusive=owner):
            (tmp_path / "active" / "known-hosts" / slot_name(1)).write_bytes(b"new")

    with pytest.raises(StateError, match="refresh"):
        bracket(tmp_path, update_pin, slots=(1,))
    assert local_evidence(tmp_path).observed == first


def test_changed_revision_discards_observations(tmp_path: Path) -> None:
    initial = install(tmp_path)

    def update(before: LocalEvidence) -> str:
        with (
            writer(tmp_path) as owner,
            installation(tmp_path, owner) as tree,
            change(tree.path, tree, before.observed, SECOND),
        ):
            return "stale"

    with pytest.raises(StateError, match="refresh"):
        bracket(tmp_path, update)
    facts, result = bracket(tmp_path, lambda current: current.bindings)
    assert facts.observed == replace(initial, revision=2)
    assert (SECOND.provider, SECOND.account_id) in result
