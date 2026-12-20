#!/usr/bin/env python3
# Prepare and discard the private sibling of a managed pin slot.
"""Only reserved private siblings may be written or removed."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import open_existing, verify_file
from compute_ops.core.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from compute_ops.core.state.pin_slots import PinSlotError, slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_paths import Hosts

SUFFIX: Final = ".replace"
_FLAGS: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW


class LeftoverError(PinSlotError):
    """A replacement sibling already exists; resolve it, never reuse it."""


def sibling_name(slot: int) -> str:
    """Name the one private sibling a slot's replacement may occupy."""
    return slot_name(slot) + SUFFIX


def require_sibling_fits(hosts: Hosts, name: str) -> None:
    """Refuse a sibling whose name or absolute path exceeds the filesystem limits."""
    too_long = len(os.fsencode(name)) > os.pathconf(hosts.fd, "PC_NAME_MAX")
    too_long = too_long or len(os.fsencode(hosts.path / name)) >= os.pathconf(
        hosts.fd, "PC_PATH_MAX"
    )
    if too_long:
        message = "Replacement file name does not fit the known-hosts directory"
        raise PinSlotError(message)


def _write_all(fd: int, content: bytes) -> None:
    view = memoryview(content)
    while view:
        view = view[os.write(fd, view) :]


def create_sibling(owner: WriterLock, hosts: Hosts, name: str, content: bytes) -> None:
    """Write the full content to a new private file and sync that file."""
    try:
        with descriptor(name, _FLAGS, directory=hosts.fd) as fd:
            os.fchmod(fd, 0o600)
            _write_all(fd, content)
            owner.sync_directory(fd)
    except FileExistsError as error:
        message = f"Replacement file {name} exists; discard the leftover first"
        raise LeftoverError(message) from error
    except OSError as error:
        message = "Cannot write or sync the replacement file; discard the leftover"
        raise StateError(message) from error


def require_sibling_bytes(hosts: Hosts, name: str, expected: bytes) -> None:
    """Reject a sibling whose bytes differ from the approved key record."""
    with ExitStack() as stack:
        fd = open_existing(stack, hosts.fd, name)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            actual = stream.read(len(expected) + 1)
        verify_file(hosts.fd, name, fd)
    if actual != expected:
        message = "The replacement bytes differ from the approved record"
        raise PinSlotError(message)


def discard_leftover(owner: WriterLock, slot: int) -> bool:
    """Remove only this slot's own private sibling and sync; True if removed.

    A sibling that is not a plain private file of this user (a link, a
    directory, another owner, group or world access, extra links, another
    mount) is refused and left untouched. No other entry is ever removed.
    """
    temp = sibling_name(slot)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        if hosts.lookup(temp) is None:
            return False
        os.unlink(temp, dir_fd=hosts.fd)
        sync_hosts(owner, hosts)
        return True
