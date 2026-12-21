#!/usr/bin/env python3
# Bind acknowledgement to the observed metadata with make pytest.
"""Changed or unsafe entries are refused; volatile sidecars may be touched."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from restore_admitted_support import corrupt_database, database, sidecar

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.restore_destination import (
    capture_destination,
    describe_uninspected,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def test_observation_that_changed_is_not_an_acknowledgement(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    install(root)
    corrupt_database(root)
    with installation_guard(root) as guard:
        seen = describe_uninspected(guard)
        database(root).write_bytes(b"different bytes")
        with pytest.raises(StateError, match="acknowledg"):
            capture_destination(guard, None, acknowledged=seen)


def test_other_active_identity_is_not_an_acknowledgement(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    first = install(root)
    corrupt_database(root)
    with installation_guard(root) as guard:
        seen = describe_uninspected(guard)
        swapped = replace(seen, inode=(seen.inode[0], seen.inode[1] + 1))
        with pytest.raises(StateError, match="acknowledg"):
            capture_destination(guard, None, acknowledged=swapped)
        where = capture_destination(guard, None, acknowledged=seen)
    assert where.inode == seen.inode
    with pytest.raises(StateError, match="marker, inode"):
        Destination(
            Stable(first.installation_id), None, swapped.inode, uninspected=seen
        )


def test_volatile_sidecar_changes_do_not_change_the_observation(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    install(root)
    corrupt_database(root)
    shm = sidecar(root, "-shm")
    with installation_guard(root) as guard:
        seen = describe_uninspected(guard)
        shm.write_bytes(b"readers mark this file")
        assert capture_destination(guard, None, acknowledged=seen).uninspected == seen


def test_write_ahead_log_is_part_of_the_observation(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    install(root)
    corrupt_database(root)
    with installation_guard(root) as guard:
        seen = describe_uninspected(guard)
        sidecar(root, "-wal")
        with pytest.raises(StateError, match="acknowledg"):
            capture_destination(guard, None, acknowledged=seen)


def _foreign(root: Path) -> None:
    (root / "active" / "intruder").write_bytes(b"x")
    (root / "active" / "intruder").chmod(0o600)


def _linked(root: Path) -> None:
    database(root).unlink()
    database(root).symlink_to(root / "elsewhere")


def _wide(root: Path) -> None:
    database(root).chmod(0o644)


@pytest.mark.parametrize("damage", [_foreign, _linked, _wide])
def test_unsafe_entries_are_refused_even_for_an_unreadable_database(
    tmp_path: Path, damage: Callable[[Path], None]
) -> None:
    root = tmp_path / "dest"
    install(root)
    corrupt_database(root)
    damage(root)
    with installation_guard(root) as guard, pytest.raises(StateError):
        describe_uninspected(guard)
