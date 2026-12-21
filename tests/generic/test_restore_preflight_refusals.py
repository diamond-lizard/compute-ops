#!/usr/bin/env python3
# Refuse unsafe, interrupted or unowned outgoing trees without gaps.
"""Only a lost active tree is disclosed; every other namespace fault is an error."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from installation_support import install
from restore_preflight_support import only_gap, seen

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import GUARD
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_lost_active_tree_is_distinct_from_absent(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    (root / "active").rename(tmp_path / "away")
    assert only_gap(root, Status.LOST) == (
        GapSection.NAMESPACE,
        GapReason.LOST_ACTIVE,
        root / "active",
    )


def test_interrupted_publication_is_a_hard_refusal(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    (root / f"stage-{uuid4().hex}").mkdir(mode=0o700)
    with pytest.raises(StateError, match="Interrupted publication"):
        seen(root)


def test_symlinked_active_tree_is_a_hard_refusal(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    (root / "active").rename(tmp_path / "away")
    (root / "active").symlink_to(tmp_path / "away")
    with pytest.raises(StateError):
        seen(root)


def test_missing_guard_in_a_managed_root_is_a_hard_refusal(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    (root / GUARD).unlink()
    with pytest.raises(StateError, match=r"installation\.lock"):
        seen(root)


def test_expired_writer_is_a_hard_refusal(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    with writer(root) as owner:
        pass
    with pytest.raises(StateError, match="Writer ownership"):
        capture_outgoing(owner)
