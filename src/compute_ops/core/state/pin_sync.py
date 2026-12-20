#!/usr/bin/env python3
# Make a judged slot file and its directory durable before its key is trusted.
"""A key becomes trust only once the file holding it is on stable storage."""

import os
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.pin_files import identity, inspect_slot, judge
from compute_ops.core.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from compute_ops.core.state.pin_slots import PinSlotError, slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PinFile, PinTarget
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.pin_paths import Hosts

_FLAGS: Final = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def _sync_file(
    owner: WriterLock, hosts: Hosts, name: str, judged: tuple[int, int, int, int]
) -> None:
    """Sync the entry only if it is still exactly the private file judged."""
    with descriptor(name, _FLAGS, directory=hosts.fd) as fd:
        current = hosts.lookup(name)
        same = current is not None and identity(current) == judged
        if not same or identity(os.fstat(fd)) != judged:
            message = "Pin file changed before it was synced; inspect the slot"
            raise PinSlotError(message)
        try:
            owner.sync_directory(fd)
        except OSError as error:
            message = "Cannot sync the pin file; inspect the slot"
            raise StateError(message) from error


def read_synced_pin(owner: WriterLock, target: PinTarget, reader: Reader) -> PinFile:
    """Judge the slot file, then sync that exact file and its directory.

    The writer's injected sync serves the file as it serves the directory. A
    key found is returned only after both syncs succeeded; an absent or empty
    file is returned as no key and nothing is synced.
    """
    seen: list[os.stat_result | None] = []

    def inspect() -> tuple[Path, os.stat_result | None]:
        found = inspect_slot(owner, target.slot)
        seen.append(found[1])
        return found

    pin = judge(inspect, target, reader)
    last = seen[-1]
    if pin.fingerprint is None or last is None:
        return pin
    name = slot_name(target.slot)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        _sync_file(owner, hosts, name, identity(last))
        sync_hosts(owner, hosts)
    return pin


def reuse_slot(owner: WriterLock, slot: int) -> Path | None:
    """Return a validated existing slot entry after syncing the directory.

    A resumed intent may find the file an earlier run created; the directory
    entry is made durable again before the file is used. None when absent.
    """
    name = slot_name(slot)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        if hosts.lookup(name) is None:
            return None
        sync_hosts(owner, hosts)
        return hosts.path / name
