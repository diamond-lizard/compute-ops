#!/usr/bin/env python3
# Build disposable installations with a recorded pin for replacement tests.
"""Real writer tenures and files; syncs are real and only observed or failed."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from installation_support import install
from observation_support import advance
from operation_support import update
from pin_support import TARGET, slot_file, write_key
from state_support import ACCOUNT

from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.locks import writer
from vast_engine.state.pin_evidence import PinFile, PinRequest
from vast_engine.state.pin_replace import begin_replacement
from vast_engine.state.pins import host_key, pending_pin

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path

    from vast_engine.state.locks import WriterLock
    from vast_engine.state.pin_evidence import PendingPin
    from vast_engine.state.pins import HostKey

OLD = PinFile(TARGET, "SHA256:first")
NEW = PinFile(TARGET, "SHA256:second")
NEW_BYTES = b"key SHA256:second\n"


def settled_pin(root: Path) -> None:
    """Record the first key through the real bootstrap and write its file."""
    install(root)
    slot_file(root).unlink()
    with writer(root) as owner:
        advance(owner, "mount")
    write_key(slot_file(root), "SHA256:first")


def sibling(root: Path) -> Path:
    """Spell the replacement sibling independently of the library under test."""
    return slot_file(root).with_name(slot_file(root).name + ".replace")


def begin(owner: WriterLock, key: str = "SHA256:second", at: int = 20) -> PendingPin:
    """Commit a replacement intent for the recorded key."""
    request = PinRequest(TARGET, expected_fingerprint=key)
    with update(owner) as db:
        return begin_replacement(db, ACCOUNT, request, OLD, at)


@contextmanager
def viewed(owner: WriterLock) -> Iterator[sqlite3.Connection]:
    """Read committed state under the live writer."""
    with installation(owner.root, owner) as tree, snapshot(tree) as db:
        yield db


def recorded(owner: WriterLock) -> tuple[PendingPin | None, HostKey | None]:
    """Return the pending intent and the recorded key of the first slot."""
    with viewed(owner) as db:
        return pending_pin(db, 1), host_key(db, 1)
