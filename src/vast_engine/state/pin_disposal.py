#!/usr/bin/env python3
# Dispose of a removing slot's pin file and retire the slot in one writer tenure.
"""No commit separates the disposal read from retirement; replays are harmless."""

import os
from typing import TYPE_CHECKING

from vast_engine.state.bindings import verify_account
from vast_engine.state.database import change, snapshot
from vast_engine.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from vast_engine.state.pin_slots import inspect_pins, slot_name
from vast_engine.state.removal import pending_disposal, retire_slot
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from vast_engine.identity import ResourceId
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.pin_paths import Hosts


def _unlink(hosts: Hosts, name: str) -> None:
    """Remove a validated private regular entry; an absent entry is already done."""
    if hosts.lookup(name) is not None:
        os.unlink(name, dir_fd=hosts.fd)


def dispose(owner: WriterLock, proof: VerifiedAccount, instance: ResourceId) -> None:
    """Finish local pin disposal for an instance whose slot is removing.

    Under one writer tenure: read the disposal, unlink the entry through the
    pinned directory (refusing links, special files and non-private files),
    sync the directory, take a fresh inventory and retire the slot in a single
    write transaction that fails if anything committed since the read. An
    absent file is not an error, so an interrupted run can simply be repeated.
    Does nothing for an instance with no removing slot.
    """
    if proof.provider != instance.provider:
        message = "The verified account does not manage this instance"
        raise StateError(message)
    with writer_tree(owner) as tree:
        with snapshot(tree) as db:
            verify_account(db, proof)
            disposal = pending_disposal(db, instance)
        if disposal is None:
            return
        with pinned_hosts(tree) as hosts:
            _unlink(hosts, slot_name(disposal.slot))
            sync_hosts(owner, hosts)
        files = inspect_pins(tree.path.parent)
        with change(tree.path, tree, disposal.observed, proof) as db:
            retire_slot(db, proof, disposal, files)
