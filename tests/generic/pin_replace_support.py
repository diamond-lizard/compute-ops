#!/usr/bin/env python3
# Build disposable installations with a recorded pin for replacement tests.
"""Real writer tenures and files; syncs are real and only observed or failed."""

import os
import stat
from contextlib import contextmanager
from pathlib import Path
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


class HostSync:
    """Sync for real; record syncs of the known-hosts directory and its files."""

    def __init__(self, root: Path, fail_at: int | None = None) -> None:
        """Fail the nth recorded sync (1-based) when ``fail_at`` is set."""
        self.hosts = slot_file(root).parent.resolve()
        self.fail_at = fail_at
        self.events: list[str] = []

    def kind(self, fd: int) -> str:
        """Name a sync of the pin directory or of a file inside it."""
        info = os.fstat(fd)
        if stat.S_ISDIR(info.st_mode):
            return "dir" if os.path.samestat(info, self.hosts.stat()) else ""
        parent = Path(f"/proc/self/fd/{fd}").readlink().parent
        return "file" if parent == self.hosts else ""

    def __call__(self, fd: int) -> None:
        """Record the sync, failing the chosen occurrence, else sync for real."""
        kind = self.kind(fd)
        if not kind:
            os.fsync(fd)
            return
        self.events.append(kind)
        if self.fail_at == len(self.events):
            raise OSError(5, "injected sync failure")
        os.fsync(fd)
