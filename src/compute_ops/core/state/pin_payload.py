#!/usr/bin/env python3
# Read a slot file's bytes once, through the pinned directory, inside a live grant.
"""The bytes are verified evidence; the pathname is never reopened by the caller."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_files import identity
from compute_ops.core.state.pin_paths import pinned_hosts
from compute_ops.core.state.pin_slots import PinSlotError, slot_name

if TYPE_CHECKING:
    from compute_ops.core.state.installation import Installation

MAX_PAYLOAD = 65536
_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK


def payload_in(tree: Installation, slot: int) -> bytes:
    """Return the slot file's whole content, refusing any change while reading.

    The entry is looked up without following links and must be a private
    regular file. It is opened relative to the pinned directory, and the opened
    file must be the very one looked up, before and after the read. Oversized
    files are refused. The caller's grant covers the read, so the caller can
    judge SQL state and these bytes together; no writer lock is involved.
    """
    name = slot_name(slot)
    with pinned_hosts(tree) as hosts:
        before = hosts.lookup(name)
        if before is None or before.st_size > MAX_PAYLOAD:
            message = "The pin file is absent or too large to inspect"
            raise PinSlotError(message)
        with os.fdopen(os.open(name, _FLAGS, dir_fd=hosts.fd), "rb") as stream:
            opened = os.fstat(stream.fileno())
            data = stream.read(MAX_PAYLOAD + 1)
        after = hosts.lookup(name)
    if after is None or not identity(before) == identity(opened) == identity(after):
        message = "Pin file changed while it was read; inspect the slot"
        raise PinSlotError(message)
    return data
