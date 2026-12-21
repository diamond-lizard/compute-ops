#!/usr/bin/env python3
# Check restore inputs against a live tree under its guard with make pytest.
"""Aliases into the managed tree are refused; backups beside it are not."""

import os
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_support import storage

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.restore_separation import require_separate_active
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_context import Storage


def _media(tmp_path: Path, *protected: Path) -> Storage:
    return replace(storage(tmp_path), protected=protected)


def test_backup_beside_the_live_tree_is_allowed(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    install(root)
    backup = root / "backups" / "b1"
    backup.mkdir(parents=True)
    with installation_guard(root) as guard:
        require_separate_active(guard, _media(tmp_path, backup))


@pytest.mark.parametrize("kind", ["inside", "hard link"])
def test_input_aliased_into_the_live_tree_is_refused(tmp_path: Path, kind: str) -> None:
    root = tmp_path / "dest"
    install(root)
    marker = root / "active" / "managed.v1"
    bad = marker
    if kind == "hard link":
        bad = tmp_path / "copy"
        os.link(marker, bad)
    with installation_guard(root) as guard, pytest.raises(StateError):
        require_separate_active(guard, _media(tmp_path, bad))
