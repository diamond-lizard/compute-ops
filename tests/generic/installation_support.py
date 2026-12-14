#!/usr/bin/env python3
# Build disposable private installations for isolation tests with make pytest.
"""Simulate a tree change under guard; do not claim atomic publication."""

import sqlite3
from pathlib import Path
from uuid import uuid4

from state_support import ACCOUNT

from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.connections import connection
from vast_engine.state.database import initialize, snapshot
from vast_engine.state.installation import guarded_installation
from vast_engine.state.installation_guard import Guard, installation_guard
from vast_engine.state.layout_entries import MARKER, RECEIPT
from vast_engine.state.locks import writer
from vast_engine.state.pin_slots import slot_name
from vast_engine.state.publication_receipt import Stable, marker
from vast_engine.state.recovery import RestoreReceipt
from vast_engine.state.restoration import stage_recovery
from vast_engine.state.transactions import Stamp


def _stage(root: Path, pin: bytes) -> Path:
    stage = root / f"stage-{uuid4().hex}"
    stage.mkdir(mode=0o700)
    (stage / "operations").mkdir(mode=0o700)
    pins = stage / "known-hosts"
    pins.mkdir(mode=0o700)
    path = pins / slot_name(1)
    path.touch(mode=0o600)
    path.write_bytes(pin)
    return stage


def install(
    root: Path,
    account: VerifiedAccount = ACCOUNT,
    pin: bytes = b"first",
) -> Stamp:
    """Stage a bound database and one pin before switching disposable trees."""
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        stage = _stage(root, pin)
        with guarded_installation(guard, owner, stage=stage.name) as tree:
            first = initialize(tree.path, tree, account)
        assert guard.require_exclusive() is owner
        _switch(root, stage, first)
    return first


def restore_copy(root: Path, expected: Stamp) -> None:
    """Reidentify only a private SQLite snapshot, never the active database."""
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        with guarded_installation(guard) as live, snapshot(live) as source:
            pins = root / "active" / "known-hosts"
            stage = _stage(root, (pins / slot_name(1)).read_bytes())
            _copy_snapshot(guard, stage, source)
        with (
            guarded_installation(guard, owner, stage=stage.name) as tree,
            connection(tree.path, tree) as db,
        ):
            result = stage_recovery(db, expected, RestoreReceipt("copy", 100))
        _switch(root, stage, result.current)


def _copy_snapshot(guard: Guard, stage: Path, source: sqlite3.Connection) -> None:
    owner = guard.require_exclusive()
    with (
        guarded_installation(guard, owner, stage=stage.name) as tree,
        connection(tree.path, tree, create=True) as db,
    ):
        source.backup(db)


def _switch(root: Path, stage: Path, first: Stamp) -> None:
    """Keep the old tree so tests can detect stale path grants."""
    layout = stage / MARKER
    layout.touch(mode=0o600)
    layout.write_bytes(marker(first.installation_id))
    active = root / "active"
    if active.exists():
        active.rename(active.with_name(f"old-{uuid4().hex}"))
    stage.rename(active)
    receipt = root / RECEIPT
    receipt.touch(mode=0o600)
    receipt.write_bytes(Stable(first.installation_id).encode())
