#!/usr/bin/env python3
# Build disposable private installations for isolation tests with make pytest.
"""Simulate a tree change under guard; do not claim atomic publication."""

from pathlib import Path
from uuid import uuid4

from state_support import ACCOUNT

from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.database import initialize
from vast_engine.state.installation import installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.pin_slots import slot_name
from vast_engine.state.transactions import Stamp


def install(
    root: Path,
    account: VerifiedAccount = ACCOUNT,
    pin: bytes = b"first",
) -> Stamp:
    """Stage a bound database and one pin before switching disposable trees."""
    stage = root / f"stage-{uuid4().hex}"
    active = root / "active"
    with writer(root, create=True) as owner:
        with installation_guard(root, exclusive=owner, prepare=True):
            stage.mkdir(mode=0o700)
        (stage / "operations").mkdir(mode=0o700)
        pins = stage / "known-hosts"
        pins.mkdir(mode=0o700)
        path = pins / slot_name(1)
        path.touch(mode=0o600)
        path.write_bytes(pin)
        with installation(root, owner, exclusive=True, stage=stage.name) as tree:
            first = initialize(tree.path, tree, account)
        with installation_guard(root, exclusive=owner) as guard:
            assert guard.require_exclusive() is owner
            _switch(active, stage)
    return first


def _switch(active: Path, stage: Path) -> None:
    """Keep the old tree so tests can detect stale path grants."""
    if active.exists():
        active.rename(active.with_name(f"old-{uuid4().hex}"))
    stage.rename(active)
