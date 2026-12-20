#!/usr/bin/env python3
# Run an injected fingerprint reader over staged known-hosts copies only.
"""A malformed reading is a finding about the captured file, never trust.

An ``OSError`` from the reader is a tool or environment failure, not a fact
about the file; it propagates and aborts the backup.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from compute_ops.core.state.backup_pins_copy import DIRECTORY

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.backup_stage import StagedDirectory
    from compute_ops.core.state.pin_files import Reader

type Failure = Literal["malformed_file"]


@dataclass(frozen=True, slots=True)
class Reading:
    """Exactly one fingerprint, or why none could be read."""

    fingerprint: str | None = None
    failure: Failure | None = None


def read_file(path: Path, reader: Reader) -> Reading:
    """Read one file with the injected reader; a malformed result is a failure."""
    try:
        found = reader(path)
    except ValueError:
        return Reading(failure="malformed_file")
    if len(found) != 1 or not found[0].strip():
        return Reading(failure="malformed_file")
    return Reading(fingerprint=found[0])


def read_staged(
    staged: StagedDirectory, pins: tuple[PinRecord, ...], reader: Reader
) -> dict[str, Reading]:
    """Read each non-empty staged copy; an empty file means no key, unread.

    The reader receives only paths below the stage's ``known-hosts``. It may
    run outside every SQLite or installation scope and must not use the
    network. Its output is never stored as evidence of trust.
    """
    base = staged.path / DIRECTORY
    return {pin.slot: read_file(base / pin.slot, reader) for pin in pins if pin.size}
