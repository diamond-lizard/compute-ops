#!/usr/bin/env python3
# Copy the known-hosts files into a backup stage and assess them against SQL evidence.
"""The caller owns the stage, guard and snapshot; nothing here is ever deleted."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_pins_compare import Finding, compare
from compute_ops.core.state.backup_pins_copy import copy_files
from compute_ops.core.state.backup_pins_provenance import Provenance, capture_provenance
from compute_ops.core.state.backup_pins_readings import read_staged
from compute_ops.core.state.backup_pins_source import source_pins
from compute_ops.core.state.backup_pins_verify import verify_copies
from compute_ops.core.state.pin_paths import pinned_hosts
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.backup_stage import StagedDirectory
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.pin_files import Reader


@dataclass(frozen=True, slots=True)
class CopiedPins:
    """Source pin records and SQL provenance, each ascending by slot.

    ``records`` hold the source size and digest that every staged copy was
    verified against. They are ready for the manifest's ``pins``.
    """

    records: tuple[PinRecord, ...]
    provenance: tuple[Provenance, ...]


def copy_pins(
    tree: Installation, db: sqlite3.Connection, staged: StagedDirectory
) -> CopiedPins:
    """Copy and verify every live known-hosts file into ``staged``.

    Call while the writer grant ``tree`` and the open source snapshot ``db``
    are held and ``staged`` is open. The stage gains a private ``known-hosts``
    directory of exclusive 0600 files, each synced and then reopened and checked
    against the source size and digest. Unsafe entries and a source that changes
    raise ``StateError``; a copy that differs raises ``SnapshotMismatchError``.
    On failure everything stays in the stage; the caller discards the stage.
    """
    if not db.in_transaction:
        message = "Expected an open source snapshot for the known-hosts copy"
        raise StateError(message)
    tree.require_writer(tree.path)
    provenance = capture_provenance(db)
    with pinned_hosts(tree) as hosts:
        records = source_pins(hosts)
        copy_files(hosts, staged, records)
    verify_copies(staged, records)
    return CopiedPins(records, provenance)


def assess_pins(
    staged: StagedDirectory, copied: CopiedPins, reader: Reader
) -> tuple[Finding, ...]:
    """Return (slot, kind) discrepancies between SQL provenance and the copies.

    Needs no installation or SQLite scope and must run while ``staged`` is
    still open. The copies are reverified before and after ``reader`` runs,
    so a changed copy raises ``SnapshotMismatchError`` instead of yielding
    findings. Findings describe capture-time evidence and never confer trust.
    """
    verify_copies(staged, copied.records)
    readings = read_staged(staged, copied.records, reader)
    verify_copies(staged, copied.records)
    return compare(copied.provenance, copied.records, readings)
