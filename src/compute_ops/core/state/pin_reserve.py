#!/usr/bin/env python3
# Reserve a pending instance's slot file exclusively before any key is written.
"""An existing entry is evidence to reconcile, never a file to reuse."""

import os
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from compute_ops.core.state.pin_slots import PinSlotError, slot_name
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin

_FLAGS: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW


class SlotOccupiedError(PinSlotError):
    """The reserved slot already holds an entry that must never be reused."""


def _create(directory: int, name: str) -> None:
    """Create one private empty file, refusing any existing entry or link."""
    try:
        with descriptor(name, _FLAGS, directory=directory) as fd:
            os.fchmod(fd, 0o600)
            os.fsync(fd)
    except FileExistsError as error:
        message = f"Pin slot entry {name} already exists; reconcile, never reuse it"
        raise SlotOccupiedError(message) from error


def reserve_slot(owner: WriterLock, pending: PendingPin) -> Path:
    """Create the slot file for a committed pending bootstrap and sync it.

    The exact pending intent must still be the stored one. The file is created
    with O_EXCL and O_NOFOLLOW at mode 0600 through the pinned directory, then
    the file and the directory are synced. Returns the validated slot path,
    which is valid only while the caller keeps the writer lock.
    """
    target = pending.request.target
    name = slot_name(target.slot)
    with writer_tree(owner) as tree:
        with snapshot(tree) as db:
            current = pending_pin(db, target.slot)
        if current != pending:
            message = "No matching pending pin write for this slot; recheck state"
            raise StateError(message)
        with pinned_hosts(tree) as hosts:
            _create(hosts.fd, name)
            sync_hosts(owner, hosts)
            return hosts.path / name
