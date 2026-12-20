#!/usr/bin/env python3
# Distinguish genuine old trust gaps from switch damage with make pytest.
"""Never accept an inventory reconstructed only from the post-crash copy."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_support import storage
from switch_support import pause_after_switch

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, Stable, marker
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _damage(active: Path, damage: str) -> None:
    pin = active / "known-hosts" / slot_name(1)
    if damage == "missing":
        pin.unlink()
    elif damage == "bytes":
        pin.write_bytes(b"other")
    elif damage == "extra":
        pin.with_name(slot_name(2)).touch(mode=0o600)
    else:
        with closing(sqlite3.connect(active / DATABASE, autocommit=True)) as db:
            _alter(db, damage)


def _alter(db: sqlite3.Connection, damage: str) -> None:
    if damage == "binding":
        db.execute("INSERT INTO binding VALUES ('other', 'account', 20)")
    else:
        db.execute("UPDATE restoration SET completed_at = 300")


@pytest.mark.parametrize("phase", list(Phase))
@pytest.mark.parametrize("damage", ["missing", "bytes", "extra", "binding", "recovery"])
def test_restart_never_discards_old_after_seal_failure(
    tmp_path: Path,
    phase: Phase,
    damage: str,
) -> None:
    root = tmp_path / "state"
    first = install(root)
    media = storage(tmp_path)
    pending = pause_after_switch(root, first, media, phase=phase)
    old = root / f"stage-{pending.token}"
    active = root / "active"
    old_inode = old.stat().st_ino
    _damage(active, damage)
    with (
        writer(root) as owner,
        pytest.raises(StateError, match=r"seal mismatch|require recovery"),
    ):
        finish_publication(owner, media)
    assert (root / RECEIPT).read_bytes() == pending.encode()
    assert old.stat().st_ino == old_inode
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (old / "known-hosts" / slot_name(1)).read_bytes() == b"first"
    assert (active / MARKER).read_bytes() == marker(pending.incoming)


@pytest.mark.parametrize("phase", list(Phase))
def test_restart_validates_new_installation_before_disposal(
    tmp_path: Path,
    phase: Phase,
) -> None:
    root = tmp_path / "state"
    first = install(root)
    media = storage(tmp_path)
    pending = pause_after_switch(root, first, media, phase=phase)
    with writer(root) as owner:
        installed = finish_publication(owner, media)
        assert installed is not None
        assert installed.installation_id == pending.incoming
        assert finish_publication(owner, media) == installed
    result = inspect_installation(root)
    assert result.layout.receipt == Stable(pending.incoming)
    assert result.recovery is not None
    assert not list(root.glob("stage-*"))
