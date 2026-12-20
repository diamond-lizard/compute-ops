#!/usr/bin/env python3
# Pin the known-hosts directory and validate slot entries under a writer grant.
"""A slot path stays valid only while its caller keeps the writer lock."""

import os
import stat
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.installation import installation
from compute_ops.core.state.managed_paths import entry, pin_directory, private_file
from compute_ops.core.state.pin_path_rules import require_plain_path
from compute_ops.core.state.pin_slots import PinSlotError, slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.locks import WriterLock

KNOWN_HOSTS: Final = "known-hosts"


@dataclass(frozen=True, slots=True)
class Hosts:
    """The pinned directory descriptor, borrowed from one installation grant."""

    path: Path
    fd: int

    def lookup(self, name: str) -> os.stat_result | None:
        """Describe a plain private entry without following it; None if absent."""
        try:
            info = entry(self.fd, name)
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(info.st_mode):
            message = f"Unexpected non-regular known-hosts entry {name}"
            raise PinSlotError(message)
        try:
            return private_file(self.fd, name)
        except StateError as error:
            raise PinSlotError(str(error)) from error


@contextmanager
def pinned_hosts(tree: Installation) -> Iterator[Hosts]:
    """Pin the known-hosts directory below a live grant; close it on exit."""
    path = tree.path.parent / KNOWN_HOSTS
    require_plain_path(str(path), PinSlotError)
    with ExitStack() as stack:
        try:
            fd = pin_directory(stack, path, tree.directory())
        except OSError as error:
            message = "Cannot pin the managed known-hosts directory"
            raise PinSlotError(message) from error
        yield Hosts(path, fd)


@contextmanager
def writer_tree(
    owner: WriterLock, *, exclusive: bool = False
) -> Iterator[Installation]:
    """Grant the tree to the live writer; ``exclusive`` holds the guard alone."""
    with installation(owner.root, owner, exclusive=exclusive) as tree:
        tree.require_writer(tree.path)
        yield tree


def entry_names(hosts: Hosts) -> tuple[str, ...]:
    """List all entry names, sorted, without consuming the descriptor."""
    try:
        with os.scandir(hosts.fd) as entries:
            return tuple(sorted(item.name for item in entries))
    except OSError as error:
        message = "Cannot list the managed known-hosts directory"
        raise PinSlotError(message) from error


def slot_path(owner: WriterLock, slot: int) -> Path:
    """Return the absolute slot file path after the grant and directory checks."""
    name = slot_name(slot)
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        hosts.lookup(name)
        return hosts.path / name


def sync_hosts(owner: WriterLock, hosts: Hosts) -> None:
    """Sync the pinned directory through the writer's injected sync."""
    try:
        owner.sync_directory(hosts.fd)
    except OSError as error:
        message = "Cannot sync the known-hosts directory; inspect the slot"
        raise StateError(message) from error
