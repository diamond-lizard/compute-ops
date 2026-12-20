#!/usr/bin/env python3
# Check verified snapshot copies, including WAL-only commits, with make pytest.
"""The copy is independent, private, sidecar-free and bound to source evidence."""

import hashlib
from dataclasses import replace
from typing import TYPE_CHECKING

from installation_support import install
from state_support import ACCOUNT, SECOND
from wal_support import committed, sidecar

from compute_ops.core.state.backup_snapshot import BackupSnapshot, copy_snapshot
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import APPLICATION_ID, SCHEMA_VERSION, TABLES
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path


def stage(tmp_path: Path) -> Path:
    """Return the snapshot path inside a private stage directory."""
    directory = tmp_path / "stage"
    directory.mkdir()
    directory.chmod(0o700)
    return directory / NAME


def take(root: Path, path: Path) -> BackupSnapshot:
    """Copy the live snapshot under the real writer lock."""
    with writer(root) as owner, installation(root) as tree, snapshot(tree) as db:
        return copy_snapshot(db, owner, path)


def test_copy_is_private_closed_and_matches_source_evidence(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    path = stage(tmp_path)
    result = take(root, path)
    data = path.read_bytes()
    assert [child.name for child in path.parent.iterdir()] == [NAME]
    assert path.stat().st_mode & 0o777 == 0o600
    assert (result.name, result.size) == (NAME, len(data))
    assert result.digest == hashlib.sha256(data).hexdigest()
    evidence = result.evidence
    assert (evidence.application_id, evidence.schema_version) == (
        APPLICATION_ID,
        SCHEMA_VERSION,
    )
    assert evidence.stamp == first
    assert evidence.bindings == ((ACCOUNT.provider, ACCOUNT.account_id),)
    assert [name for name, _ in evidence.table_digests] == list(TABLES)
    assert len(evidence.bindings_digest) == 64
    with snapshot(path) as db:
        assert stamp(db) == first


def test_wal_only_commit_is_in_the_copy_and_live_wal_is_untouched(
    tmp_path: Path,
) -> None:
    root = tmp_path / "state"
    first = committed(root)
    path = stage(tmp_path)
    result = take(root, path)
    assert result.evidence.stamp == replace(first, revision=2)
    assert (SECOND.provider, SECOND.account_id) in result.evidence.bindings
    assert [child.name for child in path.parent.iterdir()] == [NAME]
    with snapshot(path) as db:
        assert stamp(db) == replace(first, revision=2)
        assert account_id(db, SECOND.provider) == SECOND.account_id
    assert sidecar(root, "-wal").stat().st_size > 0
