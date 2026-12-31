#!/usr/bin/env python3
# Check the blacklist in new state, older state and a restored backup.
"""Refusal and restore use real published state and real backups."""

from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, by_program, writing
from destroy_support import site
from installation_support import install
from older_state_support import mark_older
from sighting_restore_support import backup, restore_over
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.core.state.blacklist_writes import remove_from_blacklist
from compute_ops.core.state.database import change
from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import SCHEMA_VERSION, OlderSchemaError
from compute_ops.maintenance import MachineIds

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp

_REFUSAL = (
    f"Older state schema {{}}; this release supports {SCHEMA_VERSION} and cannot "
    "upgrade it. Check on "
    "the provider's website that nothing recorded in this state still exists or "
    "bills, then use a new state directory, or keep using the release that wrote "
    "this one"
)


def test_new_state_has_an_empty_blacklist_in_the_current_schema(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    with viewed(root) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
        assert db.execute("SELECT * FROM blacklist").fetchall() == []


def _files(root: Path) -> dict[Path, bytes]:
    """Read every file but SQLite's transient WAL companions."""
    return {
        path: path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and not path.name.endswith(("-wal", "-shm"))
    }


def _write(root: Path, first: Stamp) -> None:
    with (
        writer(root) as owner,
        installation(root, owner) as tree,
        change(tree.path, tree, first, ACCOUNT),
    ):
        pytest.fail("writer accepted older state")


@pytest.mark.parametrize("version", [3, 4, SCHEMA_VERSION - 1])
def test_an_older_schema_is_refused_and_left_unchanged(
    tmp_path: Path, version: int
) -> None:
    root = tmp_path / "state"
    first = install(root)
    mark_older(root / "active" / DATABASE, version)
    before = _files(root)
    with pytest.raises(OlderSchemaError) as read, viewed(root):
        pytest.fail("reader accepted older state")
    with pytest.raises(OlderSchemaError):
        _write(root, first)
    assert str(read.value) == _REFUSAL.format(version)
    assert _files(root) == before
    wal = root / "active" / f"{DATABASE}-wal"
    assert not wal.exists() or wal.stat().st_size == 0


def test_a_restore_brings_back_the_entries_of_the_backup(tmp_path: Path) -> None:
    place = site(tmp_path)
    kept, automatic = by_operator(), by_program()
    added(place.bound, kept, automatic)
    saved = backup(place)
    with writing(place.bound) as db:
        assert remove_from_blacklist(db, "vast", MachineIds.of(7)) == 1
    added(place.bound, by_operator(9))
    assert isinstance(restore_over(tmp_path, place, saved), Installed)
    with viewed(place.bound.root) as db:
        assert blacklist(db) == (kept, automatic)
