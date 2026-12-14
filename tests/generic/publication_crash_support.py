#!/usr/bin/env python3
# Stop a disposable child at observed native publication boundaries for make pytest.
"""Decorate actual kernel effects; never substitute a transaction or its result."""

import os
import sqlite3
import sys
from dataclasses import dataclass, replace
from multiprocessing.connection import Connection
from pathlib import Path

from publication_support import publish_copy, storage
from state_support import ACCOUNT

from vast_engine.state.filesystem import Filesystem, native_filesystem
from vast_engine.state.layout_entries import MARKER, RECEIPT, STAGE
from vast_engine.state.locks import writer
from vast_engine.state.native_rename import Move
from vast_engine.state.publication import ensure_bound
from vast_engine.state.publication_receipt import Switch, parse_receipt
from vast_engine.state.transactions import Stamp


@dataclass(slots=True)
class Boundary:
    """Signal only at the requested effect, then wait for termination."""

    root: Path
    phase: str
    pipe: Connection
    native: Filesystem
    moved: bool = False
    removing: bool = False

    def pause(self, phase: str) -> None:
        """Bound the child lifetime even if the parent disappears."""
        if phase == self.phase:
            self.pipe.send_bytes(phase.encode())
            self.pipe.poll(30)
            raise AssertionError

    def trace(self, sql: str) -> None:
        """Observe the real initial transaction before SQLite enters COMMIT."""
        if sql == "COMMIT":
            self.pause("committing")

    def audit(self, event: str, args: tuple[object, ...]) -> None:
        """Observe only the disposable child; no changes to shared bindings."""
        if event == "os.mkdir" and str(args[0]).startswith(STAGE):
            self.pause("reserving")
        if event == "os.mkdir" and args[0] == "known-hosts":
            self.pause("reserved")
        if event == "open" and args[0] == MARKER:
            self.pause("committed")
        if self.moved and event == "os.remove" and args[0] == MARKER:
            self.removing = True
            self.pause("removing-marker")

    def observe_sqlite(self, _: object, event: str, handle: object) -> None:
        """Attach after connection initialization, not during the open audit event."""
        if event == "return" and isinstance(handle, sqlite3.Connection):
            sys.setprofile(None)
            handle.set_trace_callback(self.trace)

    def rename(self, fd: int, old: str, new: str, mode: Move) -> None:
        """Stop before or after the real active namespace transition."""
        if new == RECEIPT:
            self.pause("sealed")
        if new == "active":
            self.pause("prepared")
        self.native.rename(fd, old, new, mode)
        if new == "active":
            self.moved = True
            self.pause("renamed")

    def sync(self, fd: int) -> None:
        """Distinguish real parent barriers by their receipt and tree mapping."""
        self.native.sync_directory(fd)
        if self.removing and not os.listdir(fd):
            self.pause("marker-removed")
        if self.moved and os.path.samestat(os.fstat(fd), self.root.stat()):
            receipt = parse_receipt((self.root / RECEIPT).read_bytes())
            phase = receipt.phase.value if isinstance(receipt, Switch) else "stable"
            self.pause("synced" if phase == "prepared" else phase)


def run(root: Path, phase: str, prior: Stamp | None, pipe: Connection) -> None:
    """Run in a spawned, isolated interpreter only."""
    cut = Boundary(root, phase, pipe, native_filesystem())
    fs = replace(cut.native, rename=cut.rename, sync_directory=cut.sync)
    media = storage(root.parent, fs)
    sys.addaudithook(cut.audit)
    if phase == "committing":
        sys.setprofile(cut.observe_sqlite)
    if prior is None:
        with writer(root, create=True) as owner:
            ensure_bound(owner, media, lambda: ACCOUNT)
    else:
        publish_copy(root, prior, media)
