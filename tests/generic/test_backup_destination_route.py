#!/usr/bin/env python3
# Check explicit destination parents, final names and borrowed scopes.
"""Only private backups below the root, safe parents and absent names pass."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from backup_destination_support import make_root, opened, outside, refused

from compute_ops.core.state.backup_destination import backup_destination
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_only_the_private_backups_directory_holds_explicit_destinations(
    tmp_path: Path,
) -> None:
    root = make_root(tmp_path)
    nested = root / "backups" / "nested"
    stage = root / "backups" / ".backup-stage-kept"
    for path in (root / "backups", nested, stage):
        path.mkdir(parents=True, exist_ok=True)
        path.chmod(0o700)
    with opened(root, root / "backups" / "x") as dest:
        assert dest.final == "x"
    for inside in (nested, stage, root):
        refused(tmp_path, root, inside / "y", "backups directory itself")
    (root / "backups").chmod(0o755)
    refused(tmp_path, root, root / "backups" / "z", "private backups")


def test_other_writable_parent_needs_sticky_ownership(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    out = outside(tmp_path)
    out.chmod(0o777)
    refused(tmp_path, root, out / "b", "writable by others")
    out.chmod(0o1777)
    with opened(root, out / "b") as dest:
        assert dest.final == "b"
    assert out.stat().st_mode & 0o7777 == 0o1777


@pytest.mark.parametrize("kind", ["file", "directory", "dangling"])
def test_existing_final_entry_is_refused(tmp_path: Path, kind: str) -> None:
    root = make_root(tmp_path)
    target = outside(tmp_path) / "b"
    if kind == "file":
        target.write_text("keep")
    elif kind == "directory":
        target.mkdir()
    else:
        target.symlink_to(tmp_path / "nowhere")
    refused(tmp_path, root, target, "already exists")


def test_stage_prefix_is_reserved_in_any_case(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    refused(tmp_path, root, outside(tmp_path) / ".BACKUP-stage-x", "reserved")


def test_unavailable_mount_identity_is_refused(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    out = outside(tmp_path)

    def unavailable(_fd: int) -> int:
        raise OSError(5, "no mount id")

    broken = replace(native_filesystem(), identify=unavailable)
    with pytest.raises(StateError, match="mount"), opened(root, out / "b", broken):
        pass


def test_expired_borrowed_scopes_are_refused(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    out = outside(tmp_path)
    with writer(root) as owner, installation(root, owner) as tree:
        pass
    with (
        pytest.raises(StateError, match="xpired"),
        backup_destination(owner, tree, native_filesystem(), out / "b"),
    ):
        pass
