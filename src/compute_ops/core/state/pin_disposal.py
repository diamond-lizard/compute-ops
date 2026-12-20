#!/usr/bin/env python3
# Dispose of a removing slot's pin file and retire the slot in one writer tenure.
"""No commit separates the disposal read from retirement; replays are harmless."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from compute_ops.core.state.pin_replace_sibling import sibling_name
from compute_ops.core.state.pin_slots import inspect_pins, slot_name
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.removal import pending_disposal, retire_slot
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_paths import Hosts
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _unlink(hosts: Hosts, name: str) -> None:
    """Remove a validated private regular entry; an absent entry is already done."""
    if hosts.lookup(name) is not None:
        os.unlink(name, dir_fd=hosts.fd)


def dispose(
    owner: WriterLock, proof: VerifiedAccount, instance: ResourceId, at: int
) -> None:
    """Finish local pin disposal for an instance whose slot is removing.

    Under one writer tenure: read the disposal, unlink the slot's own entry and
    any replacement sibling an interrupted key replacement left, through the
    pinned directory (refusing links, special files and non-private files, and
    touching no other entry), sync the directory, take a fresh inventory and
    retire the slot in a single
    write transaction that fails if anything committed since the read. While a
    restoration recovery is pending, that write is audited as a disposal made
    at the given time, so recovery can settle. An absent file is not an error,
    so an interrupted run can simply be repeated. Does nothing for an instance
    with no removing slot.
    """
    if proof.provider != instance.provider:
        message = "The verified account does not manage this instance"
        raise StateError(message)
    with writer_tree(owner) as tree:
        with snapshot(tree) as db:
            verify_account(db, proof)
            disposal = pending_disposal(db, instance)
            recovering = pending_recovery(db) is not None
        if disposal is None:
            return
        with pinned_hosts(tree) as hosts:
            _unlink(hosts, sibling_name(disposal.slot))
            _unlink(hosts, slot_name(disposal.slot))
            sync_hosts(owner, hosts)
        files = inspect_pins(tree.path.parent)
        audit = None
        if recovering:
            audit = Resolution(
                action=Action.DISPOSE,
                kind=ResourceKind.INSTANCE,
                native_id=instance.native_id,
                at=at,
            )
        with write(tree, Decision(disposal.observed, proof, at), audit) as db:
            retire_slot(db, proof, disposal, files)
