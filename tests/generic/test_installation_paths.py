#!/usr/bin/env python3
# Check non-creating readers and unsafe installation layouts with make pytest.
"""Reject damaged or aliased paths instead of repairing them during reads."""

from pathlib import Path

import pytest
from installation_support import install

from vast_engine.state.installation import installation
from vast_engine.state.installation_files import DATABASE
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence


def test_reader_and_writer_do_not_rebuild_missing_guard(tmp_path: Path) -> None:
    with pytest.raises(StateError, match="Cannot guard"):
        local_evidence(tmp_path)
    assert not list(tmp_path.iterdir())
    with (
        pytest.raises(StateError, match="requires a writer"),
        installation_guard(tmp_path, prepare=True),
    ):
        pytest.fail("reader created a guard")
    install(tmp_path)
    lock = tmp_path / "installation.lock"
    lock.unlink()
    with (
        writer(tmp_path) as owner,
        pytest.raises(StateError, match="Cannot guard"),
        installation_guard(tmp_path, exclusive=owner, prepare=True),
    ):
        pytest.fail("writer silently replaced a lost guard")
    assert not lock.exists()


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_database_aliases_are_rejected(tmp_path: Path, suffix: str) -> None:
    original = tmp_path / "original"
    original.touch(mode=0o600)
    install(tmp_path)
    path = tmp_path / "active" / (DATABASE + suffix)
    path.unlink(missing_ok=True)
    path.hardlink_to(original)
    with pytest.raises(StateError, match="linked"):
        local_evidence(tmp_path)
    assert path.samefile(original)
    assert not original.read_bytes()


def test_guard_alias_of_database_is_not_opened(tmp_path: Path) -> None:
    install(tmp_path)
    lock = tmp_path / "installation.lock"
    lock.unlink()
    lock.hardlink_to(tmp_path / "active" / DATABASE)
    with pytest.raises(StateError, match="linked"):
        local_evidence(tmp_path)


def test_missing_database_is_not_initialised(tmp_path: Path) -> None:
    install(tmp_path)
    path = tmp_path / "active" / DATABASE
    path.unlink()
    with pytest.raises(StateError, match="Missing active"):
        local_evidence(tmp_path)
    assert not path.exists()


def test_untrusted_guard_permissions_are_not_repaired(tmp_path: Path) -> None:
    install(tmp_path)
    lock = tmp_path / "installation.lock"
    lock.chmod(0o640)
    with pytest.raises(StateError, match="private"):
        local_evidence(tmp_path)
    assert lock.stat().st_mode & 0o040


def test_reject_redirected_active_directory(tmp_path: Path) -> None:
    install(tmp_path)
    active = tmp_path / "active"
    moved = active.rename(tmp_path / "other")
    active.symlink_to(moved, target_is_directory=True)
    with pytest.raises(StateError, match="Cannot access"):
        local_evidence(tmp_path)
    assert active.is_symlink()


@pytest.mark.parametrize("stage", ["active", "../active", "", "stage-../other"])
def test_staging_grant_cannot_redirect_to_active(tmp_path: Path, stage: str) -> None:
    install(tmp_path)
    with (
        writer(tmp_path) as owner,
        pytest.raises(StateError, match="staging"),
        installation(tmp_path, owner, exclusive=True, stage=stage),
    ):
        pytest.fail("invalid staging grant")
