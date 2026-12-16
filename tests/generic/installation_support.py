#!/usr/bin/env python3
# Build disposable private installations for isolation tests with make pytest.
"""Simulate guard fixtures only; use the actual publisher for recovery transitions."""

from pathlib import Path
from uuid import uuid4

from publication_support import publish_copy, storage
from state_support import ACCOUNT

from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.database import initialize
from vast_engine.state.installation import guarded_installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.layout_entries import MARKER, RECEIPT, STAGE
from vast_engine.state.locks import WriterLock, writer
from vast_engine.state.pin_slots import slot_name
from vast_engine.state.publication_context import Destination
from vast_engine.state.publication_receipt import Stable, marker
from vast_engine.state.publication_stage import Stage
from vast_engine.state.transactions import Stamp


def _stage(root: Path, pin: bytes) -> Path:
    stage = root / f"{STAGE}{uuid4().hex}"
    stage.mkdir(mode=0o700)
    (stage / "operations").mkdir(mode=0o700)
    pins = stage / "known-hosts"
    pins.mkdir(mode=0o700)
    path = pins / slot_name(1)
    path.touch(mode=0o600)
    path.write_bytes(pin)
    return stage


def _reserve(owner: WriterLock, path: Path) -> Stage:
    """Admit the hand-built fixture as this writer's own reservation."""
    info = path.stat()
    token = path.name.removeprefix(STAGE)
    stage = Stage(token, (info.st_dev, info.st_ino), Destination(None, None, None))
    owner.activity.reserve_stage(stage.token, stage.inode)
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
        with guarded_installation(guard, owner, stage=_reserve(owner, stage)) as tree:
            first = initialize(tree.path, tree, account)
        assert guard.require_exclusive() is owner
        _switch(root, stage, first)
    return first


def restore_copy(root: Path, expected: Stamp) -> None:
    """Exercise actual private publication for a bound recovery copy."""
    publish_copy(root, expected, storage(root.parent))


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
