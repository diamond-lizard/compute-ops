#!/usr/bin/env python3
# Exercise backup publication with real disposable SQLite installations.
"""Verify bundle contents, reported trust gaps and pre-publication refusals."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install

from vast_engine.state.backup import BackupMedia, backup_state
from vast_engine.state.backup_manifest_codec import decode_manifest
from vast_engine.state.backup_snapshot_files import NAME
from vast_engine.state.database import snapshot
from vast_engine.state.locks import WriterBusyError, writer
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path


def _fingerprint(_: Path) -> tuple[str, ...]:
    return ("SHA256:local-test-key",)


def test_backup_publishes_verified_bundle_and_reports_capture_gap(
    tmp_path: Path,
) -> None:
    root = tmp_path / "source"
    initial = install(root, pin=b"a local public test key")
    result = backup_state(root, _fingerprint)
    assert result.path.parent == root / "backups"
    assert {p.name for p in result.path.iterdir()} == {
        NAME,
        "manifest.json",
        "known-hosts",
    }
    manifest = decode_manifest((result.path / "manifest.json").read_bytes())
    assert manifest == result.manifest
    assert (manifest.installation_id, manifest.revision) == (
        initial.installation_id,
        initial.revision,
    )
    assert [(item.slot, item.kind) for item in manifest.discrepancies] == [
        ("0000000000000001", "unrecorded_file")
    ]
    assert (result.path / "known-hosts" / manifest.pins[0].slot).read_bytes() == (
        b"a local public test key"
    )
    with snapshot(result.path / NAME) as db:
        assert stamp(db) == initial


def test_backup_refuses_busy_and_missing_installations(tmp_path: Path) -> None:
    root = tmp_path / "source"
    with pytest.raises(StateError, match="directory"):
        backup_state(root, _fingerprint)
    assert not root.exists()
    install(root)
    with writer(root), pytest.raises(WriterBusyError, match="busy"):
        backup_state(root, _fingerprint)
    assert not (root / "backups").exists()


def test_backup_space_refusal_leaves_explicit_destination_unpublished(
    tmp_path: Path,
) -> None:
    root = tmp_path / "source"
    install(root)
    parent = tmp_path / "target"
    parent.mkdir()
    media = BackupMedia(available=lambda _: 0)
    with pytest.raises(StateError, match="Insufficient space"):
        backup_state(root, _fingerprint, parent / "backup", media=media)
    assert list(parent.iterdir()) == []
