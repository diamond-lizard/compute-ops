#!/usr/bin/env python3
# Exercise protected destination checks before writer preparation.
"""A refused destination must not modify the backup or create coordination."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from publication_support import storage
from state_support import ACCOUNT

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _inventory(path: Path) -> dict[Path, tuple[int, int, int]]:
    result = {}
    for item in (path, *path.rglob("*")):
        info = item.lstat()
        result[item] = (info.st_ino, info.st_mode, info.st_mtime_ns)
    return result


@pytest.mark.parametrize("suffix", [".", "state", "a/b/state", "existing/new"])
def test_untouched_backup(tmp_path: Path, suffix: str) -> None:
    backup = tmp_path / "backup"
    backup.mkdir(mode=0o700)
    (backup / "existing").mkdir(mode=0o700)
    (backup / "keep").write_bytes(b"original")
    alias = tmp_path / "alias"
    alias.symlink_to(backup, target_is_directory=True)
    media = replace(storage(tmp_path), protected=(backup,))
    before = _inventory(backup)
    for target in (backup, alias):
        with (
            pytest.raises(StateError, match="Protected input"),
            writer(target / suffix, create=True, inputs=media) as owner,
        ):
            ensure_bound(owner, media, lambda: pytest.fail("unexpected account check"))
    assert _inventory(backup) == before
    assert (backup / "keep").read_bytes() == b"original"


def test_missing_evidence_blocks_creation(tmp_path: Path) -> None:
    media = replace(storage(tmp_path), protected=(tmp_path / "missing",))
    root = tmp_path / "new" / "state"
    with (
        pytest.raises(StateError, match="verify protected"),
        writer(root, create=True, inputs=media),
    ):
        pytest.fail("writer acquired")
    assert not list(tmp_path.iterdir())


def test_unrelated_backup_survives_first_use(tmp_path: Path) -> None:
    backup = tmp_path / "backup"
    backup.mkdir()
    media = replace(storage(tmp_path), protected=(backup,))
    before = _inventory(backup)
    root = tmp_path / "new" / "state"
    with writer(root, create=True, inputs=media) as owner:
        first = ensure_bound(owner, media, lambda: ACCOUNT)
    assert _inventory(backup) == before
    assert inspect_installation(root).observed == first


def test_changed_declaration_refused_before_guard(tmp_path: Path) -> None:
    backup = tmp_path / "backup"
    backup.mkdir()
    media = replace(storage(tmp_path), protected=(backup,))
    root = tmp_path / "state"
    with (
        writer(root, create=True, inputs=media) as owner,
        pytest.raises(StateError, match="writer admission"),
    ):
        ensure_bound(owner, storage(tmp_path), lambda: pytest.fail("unexpected"))
    assert not (root / "installation.lock").exists()
