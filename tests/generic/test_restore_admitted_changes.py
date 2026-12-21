#!/usr/bin/env python3
# Refuse a destination that changed after acknowledgement with make pytest.
"""Checked before any stage is reserved; volatile sidecars are exempt."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from restore_admitted_stage import blind, stage_admitted
from restore_admitted_support import corrupt_database, database, sidecar
from restore_stage_fixtures import consistent
from restore_stage_site import destination
from restore_stage_support import stage_dir

from compute_ops.core.state.layout_entries import MARKER
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _append(root: Path) -> None:
    database(root).write_bytes(b"not a database, now longer")


def _log(root: Path) -> None:
    sidecar(root, "-wal")


def _readonly(root: Path) -> None:
    database(root).chmod(0o400)


@pytest.mark.parametrize("change", [_append, _log, _readonly])
def test_change_after_acknowledgement_is_refused_before_any_stage(
    tmp_path: Path, change: Callable[[Path], None]
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    install(root)
    corrupt_database(root)
    with destination(tmp_path) as site:
        where, _ = blind(site)
        change(root)
        with pytest.raises(StateError, match="after acknowledgement"):
            stage_admitted(site, fx, where)
    assert stage_dir(root) == []
    assert (root / "active" / MARKER).exists()


def test_volatile_sidecar_change_after_acknowledgement_is_allowed(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    install(root)
    corrupt_database(root)
    shm = sidecar(root, "-shm")
    with destination(tmp_path) as site:
        where, _ = blind(site)
        shm.write_bytes(b"touched by a reader")
        staged = stage_admitted(site, fx, where)
    assert stage_dir(root) == [root / staged.stage.name]
