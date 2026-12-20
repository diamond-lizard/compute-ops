#!/usr/bin/env python3
# Build disposable installations with a pending or removing pin slot for make pytest.
"""Real writer tenures and files; the fixture's own slot file is removed first."""

import os
from typing import TYPE_CHECKING

from handoff_support import explicit
from installation_support import install
from observation_support import advance
from operation_support import decision

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.pin_evidence import PinTarget
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.pins import pending_pin
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin

TARGET = PinTarget(ResourceId("vast", "0009"), 1, "example.invalid:22")


def slot_file(root: Path, slot: int = 1) -> Path:
    """Spell the slot entry independently of the library under test."""
    return root / "active" / "known-hosts" / slot_name(slot)


def fingerprints(path: Path) -> tuple[str, ...]:
    """Behave like a fingerprint tool: one token per key line."""
    lines = path.read_text().splitlines()
    return tuple(line.split()[-1] for line in lines if line.startswith("key "))


def never(path: Path) -> tuple[str, ...]:
    """Fail the test if a reader runs where evidence must be refused first."""
    message = f"reader must not run for {path}"
    raise AssertionError(message)


def write_key(path: Path, *prints: str) -> None:
    """Write private key lines the way OpenSSH appends them."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.writelines(f"key {item}\n" for item in prints)


def pending(owner: WriterLock) -> PendingPin:
    """Read the committed bootstrap intent of the first instance."""
    with installation(owner.root, owner) as tree, snapshot(tree) as db:
        found = pending_pin(db, 1)
    assert found is not None
    return found


def pending_instance(root: Path) -> PendingPin:
    """Stop after begin_pin committed and before any slot file exists."""
    install(root)
    slot_file(root).unlink()
    with writer(root) as owner:
        advance(owner, "ssh")
        return pending(owner)


def removing_instance(root: Path, *, reserved: bool = True) -> None:
    """Delete the first instance so its slot is removing, optionally with a file."""
    install(root)
    slot_file(root).unlink()
    with writer(root) as owner:
        advance(owner, "successful")
    if reserved:
        write_key(slot_file(root), "SHA256:first")
    with writer(root) as owner:
        _, receipt = explicit(owner)
        settle(owner, decision(owner, 12), receipt)


def slot_state(root: Path) -> str:
    """Return the stored state of the first slot after a writer has left."""
    with installation(root) as tree, snapshot(tree) as db:
        row = db.execute("SELECT state FROM pin_slot WHERE slot = 1").fetchone()
    return str(row[0])
