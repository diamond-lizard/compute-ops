#!/usr/bin/env python3
# Reopen staged known-hosts copies independently and compare them with the source.
"""Any difference here is a corrupt copy, never a pin discrepancy at capture."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_pins_copy import DIRECTORY
from compute_ops.core.state.backup_pins_source import read_digest
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_stage import Outcome
from compute_ops.core.state.managed_paths import (
    open_existing,
    pin_directory,
    verify_file,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.backup_stage import StagedDirectory


def _verify_pin(staged: StagedDirectory, directory: int, pin: PinRecord) -> None:
    with ExitStack() as stack:
        fd = open_existing(stack, directory, pin.slot)
        staged.filesystem.require_mount(fd, staged.mount)
        if read_digest(fd) != (pin.size, pin.digest):
            message = "Staged known-hosts bytes differ from the source"
            raise StateError(message)
        verify_file(directory, pin.slot, fd)


def _check(staged: StagedDirectory, pins: tuple[PinRecord, ...]) -> None:
    with ExitStack() as stack:
        into = pin_directory(stack, staged.path / DIRECTORY, staged.fd)
        staged.filesystem.require_mount(into, staged.mount)
        with os.scandir(into) as entries:
            names = sorted(item.name for item in entries)
        if names != [pin.slot for pin in pins]:
            message = "Staged known-hosts names differ from the captured inventory"
            raise StateError(message)
        for pin in pins:
            _verify_pin(staged, into, pin)


def verify_copies(staged: StagedDirectory, pins: tuple[PinRecord, ...]) -> None:
    """Reopen the open stage's copies against source names, sizes and digests.

    A stage that is closed, gone or replaced raises ``StateError``. Any
    difference in names, type, owner, mode, links, mount, size or digest raises
    ``SnapshotMismatchError``: the copy is corrupt whatever the source held.
    """
    if staged.outcome is not Outcome.OPEN:
        message = "Backup stage is no longer open for known-hosts verification"
        raise StateError(message)
    staged.verify()
    try:
        _check(staged, pins)
    except (OSError, StateError) as error:
        message = "Backup known-hosts copy differs from its source at capture"
        raise SnapshotMismatchError(message) from error
