#!/usr/bin/env python3
# Build an unrelated installation the real publisher refuses to create.
"""Guard control only: two renames stand in for an exchange of foreign trees."""

from typing import TYPE_CHECKING
from uuid import uuid4

from state_support import ACCOUNT

from compute_ops.core.state.database import initialize
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout_entries import MARKER, RECEIPT, STAGE
from compute_ops.core.state.locks import WriterLock, writer
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_receipt import Stable, marker
from compute_ops.core.state.publication_stage import Stage

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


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


def simulated_install(
    root: Path,
    account: VerifiedAccount = ACCOUNT,
    pin: bytes = b"first",
) -> Stamp:
    """Swap in an unrelated tree for what first use and recovery refuse to make.

    The publisher admits only a verified Vast owner and never replaces a managed
    tree, and a restored copy is a recovery installation. Tests needing a
    non-Vast owner, or an ordinary replacement under another account, use this.
    """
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
