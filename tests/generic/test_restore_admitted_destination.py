#!/usr/bin/env python3
# Capture readable, unreadable, absent, lost and interrupted destinations.
"""Layout and metadata only: the live database is never opened or changed."""

import shutil
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from installation_support import install
from restore_admitted_support import (
    corrupt_database,
    facts,
    lock_database,
    remove_database,
)

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.restore_destination import (
    capture_destination,
    describe_uninspected,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def test_readable_destination_keeps_its_stamp_receipt_and_inode(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    first = install(root)
    with installation_guard(root) as guard:
        where = capture_destination(guard, first)
        with pytest.raises(StateError, match="differs"):
            capture_destination(guard, Stamp("f" * 32, 1))
    info = (root / "active").stat()
    assert where.previous == Stable(first.installation_id)
    assert (where.active, where.uninspected) == (first, None)
    assert where.inode == (info.st_dev, info.st_ino)


@pytest.mark.parametrize("damage", [remove_database, lock_database, corrupt_database])
def test_unreadable_destination_needs_the_exact_acknowledged_observation(
    tmp_path: Path, damage: Callable[[Path], None]
) -> None:
    root = tmp_path / "dest"
    first = install(root)
    damage(root)
    before = facts(root)
    with installation_guard(root) as guard:
        with pytest.raises(StateError, match="acknowledg"):
            capture_destination(guard, None)
        seen = describe_uninspected(guard)
        where = capture_destination(guard, None, acknowledged=seen)
        with pytest.raises(StateError, match="differs"):
            capture_destination(guard, first, acknowledged=seen)
    assert (where.active, where.uninspected) == (None, seen)
    assert where.outgoing == first.installation_id
    assert facts(root) == before


def test_absent_root_is_captured_without_prior_loss(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        assert capture_destination(guard, None) == Destination(None, None, None)
        with pytest.raises(StateError, match="No active"):
            capture_destination(guard, Stamp("f" * 32, 1))


def test_lost_destination_keeps_its_prior_receipt(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    first = install(root)
    shutil.rmtree(root / "active")
    with installation_guard(root) as guard:
        where = capture_destination(guard, None)
        with pytest.raises(StateError, match="No active"):
            capture_destination(guard, first)
    assert where == Destination(Stable(first.installation_id), None, None)


def test_interrupted_publication_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "dest"
    install(root)
    (root / f"stage-{uuid4().hex}").mkdir(mode=0o700)
    with installation_guard(root) as guard:
        with pytest.raises(StateError, match="Interrupted"):
            capture_destination(guard, None)
        with pytest.raises(StateError, match="No managed"):
            describe_uninspected(guard)
