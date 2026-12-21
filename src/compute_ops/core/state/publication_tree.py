#!/usr/bin/env python3
# Validate managed contents and directory identities before moving any tree.
"""Only known private entries on this mount are eligible for disposal."""

import os
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import MARKER, STAGE
from compute_ops.core.state.layout_files import read_marker
from compute_ops.core.state.managed_paths import (
    directory_identity,
    pin_directory,
    private_file,
)
from compute_ops.core.state.operation_ids import lock_name
from compute_ops.core.state.publication_receipt import identity
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from compute_ops.core.state.publication_io import Publication

CHILDREN: Final = ("known-hosts", "operations")
_FILES: Final = frozenset({DATABASE, DATABASE + "-shm", DATABASE + "-wal", MARKER})


@dataclass(frozen=True, slots=True)
class Tree:
    """A short-lived directory grant that cannot follow a renamed parent."""

    job: Publication
    path: Path
    fd: int

    def child(self, stack: ExitStack, name: str) -> Tree:
        """Pin one managed child and reject mount crossings."""
        path = self.path / name
        fd = pin_directory(stack, path, self.fd)
        self.job.fs.require_mount(fd, self.job.mount)
        if self.job.protected.identities:
            self.job.protected.exclude(os.fstat(fd))
        return Tree(self.job, path, fd)

    def files(self) -> dict[str, os.stat_result]:
        """Reject every foreign filename and non-private file before any unlink."""
        with os.scandir(self.fd) as entries:
            names = {item.name for item in entries}
        if self.path.name not in CHILDREN:
            names.difference_update(CHILDREN)
        contents = {}
        for name in names:
            validate_entry(self.path.name, name)
            info = private_file(self.fd, name)
            self.job.protected.exclude(info)
            contents[name] = info
        return contents

    def require_marker(self, expected: str) -> None:
        """Match the actual independent marker before using the tree."""
        if read_marker(self.path, self.fd) != expected:
            message = f"Unexpected managed installation at {self.path}"
            raise StateError(message)

    def require_inode(self, expected: tuple[int, int]) -> None:
        """Reject directory substitution across an interrupted local step."""
        if directory_identity(self.fd) != expected:
            message = f"Directory changed during publication: {self.path}"
            raise StateError(message)


def pin(stack: ExitStack, job: Publication, name: str) -> Tree:
    """Open only a known sibling under the same qualified root."""
    if name != "active" and name != STAGE + identity(name.removeprefix(STAGE)):
        message = "Not a managed publication sibling"
        raise StateError(message)
    job.protect(name)
    return Tree(job, job.guard.root, job.root).child(stack, name)


def validate_entry(directory: str, name: str) -> None:
    """Refuse any filename that is not a known managed entry of ``directory``."""
    if directory == "operations":
        allowed = name == lock_name(name.removesuffix(".lock"))
    elif directory == "known-hosts":
        allowed = bool(re.fullmatch("[0-7][0-9a-f]{15}", name)) and int(name, 16) > 0
    else:
        allowed = name in _FILES
    if not allowed:
        message = f"Unexpected installation entry: {directory}/{name}"
        raise StateError(message)
