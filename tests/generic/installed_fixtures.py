"""Opt-in fixtures for tests that start with an ordinary installed state."""

from dataclasses import replace
from shutil import copytree, ignore_patterns
from typing import TYPE_CHECKING

import pytest
from destroy_support import Site, site, site_from_bound

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import GUARD, MARKER, RECEIPT, WRITER
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


@pytest.fixture(scope="session")
def installed_seed(tmp_path_factory: pytest.TempPathFactory) -> Bound:
    """Publish one pristine, closed seed and never reopen it."""
    seed = site(tmp_path_factory.getbasetemp() / "installed-seed").bound
    root = seed.root
    assert {path.name for path in root.iterdir()} == {"active", GUARD, RECEIPT, WRITER}
    active = root / "active"
    empty = ("known-hosts", "operations")
    companions = {f"{DATABASE}-wal", f"{DATABASE}-shm"}
    entries = {path.name for path in active.iterdir()} - companions
    assert entries == {DATABASE, MARKER, *empty}
    wal = active / f"{DATABASE}-wal"
    assert not wal.exists() or wal.stat().st_size == 0
    assert all(not any((active / name).iterdir()) for name in empty)
    return seed


@pytest.fixture
def installed_bound(tmp_path: Path, installed_seed: Bound) -> Bound:
    """Copy closed state into new files and reopen through the normal reader.

    Use only for tests that consume one ordinary installation and do not test
    publication, storage qualification, recovery, or installation identity.
    """
    root = tmp_path / "state"
    sidecars = ignore_patterns(f"{DATABASE}-wal", f"{DATABASE}-shm")
    copytree(installed_seed.root, root, ignore=sidecars)
    assert local_evidence(root).observed == installed_seed.first
    return replace(installed_seed, root=root)


@pytest.fixture
def installed_site(installed_bound: Bound) -> Site:
    """Give an isolated installation a fresh caller proof, clock and waits."""
    return site_from_bound(installed_bound)
