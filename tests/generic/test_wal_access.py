#!/usr/bin/env python3
# Exercise WAL permissions with real unprivileged operations and make pytest.
"""Never convert access failures to an empty, stale or writable snapshot."""

import os
import stat
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import SECOND
from wal_support import committed, sidecar

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextmanager
def _restrict(path: Path, mode: int, denied: int) -> Iterator[None]:
    """Require actual permission denial and always restore fixture permissions."""
    original = stat.S_IMODE(path.stat().st_mode)
    path.chmod(mode)
    try:
        assert not os.access(path, denied), "Run storage checks as an unprivileged user"
        yield
    finally:
        path.chmod(original)


@pytest.mark.parametrize("suffix", ["-wal", "-shm", ""])
def test_unreadable_component_preserves_committed_rows(
    tmp_path: Path,
    suffix: str,
) -> None:
    root = tmp_path / "state"
    first = committed(root)
    protected = sidecar(root, suffix)
    before = protected.stat()
    with _restrict(protected, 0o000, os.R_OK):
        with pytest.raises(StateError, match="restore owner access"):
            local_evidence(root)
        assert os.path.samestat(before, protected.stat())
        assert protected.stat().st_size == before.st_size
    evidence = local_evidence(root)
    assert evidence.observed == replace(first, revision=2)
    assert (SECOND.provider, SECOND.account_id) in evidence.bindings


def test_missing_index_with_no_creation_permission(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = committed(root)
    index = sidecar(root, "-shm")
    index.unlink()
    active = root / "active"
    original = set(active.iterdir())
    with _restrict(active, 0o500, os.W_OK):
        with pytest.raises(StateError, match=r"WAL|access"):
            inspect_installation(root)
        assert set(active.iterdir()) == original
    assert inspect_installation(root).observed == replace(first, revision=2)


def test_inaccessible_parent_does_not_trigger_repair(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = committed(root)
    active = root / "active"
    witness = (root / RECEIPT).read_bytes()
    marker = (active / MARKER).read_bytes()
    with (
        _restrict(active, 0o000, os.X_OK),
        pytest.raises(StateError, match="access"),
    ):
        inspect_installation(root)
    assert (root / RECEIPT).read_bytes() == witness
    assert (active / MARKER).read_bytes() == marker
    assert local_evidence(root).observed == replace(first, revision=2)
