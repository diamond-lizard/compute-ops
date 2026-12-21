#!/usr/bin/env python3
# Build a real backup with an unresolved delete and a different installed root.
"""Disposable real installations; the backup is never modified after capture."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from backup_pins_support import settled
from installation_support import install
from pin_support import fingerprints
from restore_install_crash_facts import DELETES, KEPT, TRIES, Kept, kept, rows

from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp

OUTGOING: Final = b"outgoing key"
_IMMUTABLE: Final = "&immutable=1"


@dataclass(frozen=True, slots=True)
class Job:
    """Picklable inputs of one child restoration; storage is built in the child."""

    source: Path
    scratch: Path
    gap: bool


@dataclass(frozen=True, slots=True)
class World:
    """A real outgoing installation and a real backup with an unresolved delete."""

    root: Path
    job: Job
    first: Stamp
    backup_id: str
    deletes: list[tuple[object, ...]]
    tries: list[tuple[object, ...]]
    kept: Kept


def build(tmp_path: Path, *, gap: bool = False) -> World:
    """Back up an unresolved delete; install another tree, optionally database-less."""
    source = tmp_path / "source"
    settled(source, "cleanup_instance")
    backup = backup_state(source, fingerprints).path
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    root = tmp_path / "dest"
    first = install(root, pin=OUTGOING)
    (root / KEPT).write_bytes(b"unrelated")
    if gap:
        (root / "active" / DATABASE).unlink()
    file = backup / NAME
    query = "SELECT installation_id FROM installation"
    ((backup_id,),) = rows(file, query, _IMMUTABLE)
    deletes, tries = rows(file, DELETES, _IMMUTABLE), rows(file, TRIES, _IMMUTABLE)
    assert len(deletes) == 1
    assert deletes[0][-1] is None
    assert [row[1:3] for row in tries] == [(1, "refused"), (2, "in_flight")]
    job = Job(backup, scratch, gap)
    return World(root, job, first, str(backup_id), deletes, tries, kept(root))
