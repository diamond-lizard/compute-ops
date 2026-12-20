#!/usr/bin/env python3
# Inventory the live known-hosts files and digest them as backup evidence.
"""Accept only canonical, private, singly linked regular files on this mount."""

import hashlib
import os
import re
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_manifest_records import PinRecord
from compute_ops.core.state.backup_manifest_types import MAX_ENTRIES
from compute_ops.core.state.managed_paths import open_existing, verify_file
from compute_ops.core.state.pin_paths import entry_names
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.pin_paths import Hosts

CHUNK: Final = 1 << 20
_SLOT: Final = re.compile(r"[0-7][0-9a-f]{15}")


def require_slot(name: str) -> None:
    """Accept only a fixed-width lowercase slot from 1 to the signed maximum."""
    if _SLOT.fullmatch(name) is None or int(name, 16) == 0:
        message = f"Unexpected known-hosts entry: {name!r}"
        raise StateError(message)


def read_digest(fd: int) -> tuple[int, str]:
    """Hash an open file from its start and require a stable size."""
    hasher = hashlib.sha256()
    size = 0
    while chunk := os.read(fd, CHUNK):
        hasher.update(chunk)
        size += len(chunk)
    if os.fstat(fd).st_size != size:
        message = "File size changed while it was being read"
        raise StateError(message)
    return size, hasher.hexdigest()


def source_pins(hosts: Hosts) -> tuple[PinRecord, ...]:
    """Digest every entry of the pinned live directory, ascending by slot.

    Refuses any name that is not a canonical slot, any link, non-regular file,
    foreign owner, group or world access, extra hard link or mount crossing.
    """
    names = entry_names(hosts)
    if len(names) > MAX_ENTRIES:
        message = "Too many known-hosts entries for one backup"
        raise StateError(message)
    records = []
    for name in names:
        require_slot(name)
        with ExitStack() as stack:
            fd = open_existing(stack, hosts.fd, name)
            size, digest = read_digest(fd)
            verify_file(hosts.fd, name, fd)
        records.append(PinRecord(slot=name, size=size, digest=digest))
    return tuple(records)
