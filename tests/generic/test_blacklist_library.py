#!/usr/bin/env python3
# Check the blacklist functions of compute_ops.maintenance on real state.
"""They need no session, create no state and touch no other record."""

from typing import TYPE_CHECKING

import pytest
from destroy_support import site
from resource_fixtures import adopted
from sighting_restore_support import backup, restore_over
from state_fixtures import bind, viewed

from compute_ops.core.state.publication_queries import SELECTS
from compute_ops.maintenance import (
    AddedBy,
    BlacklistEntry,
    BlacklistListing,
    Machine,
    blacklist_machine,
    read_blacklist,
    unblacklist_machine,
)
from compute_ops.types import NoRecordsError, ResourceKind, StateError

if TYPE_CHECKING:
    from pathlib import Path

MACHINE = Machine("vast", 7)


def _now() -> int:
    return 42


def _others(root: Path) -> dict[str, list[tuple[object, ...]]]:
    """Read every table but the blacklist and the revision counter."""
    with viewed(root) as db:
        return {
            name: [tuple(row) for row in db.execute(sql)]
            for name, sql in SELECTS
            if name not in ("blacklist", "installation")
        }


def test_add_read_and_remove_leave_other_records_alone(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    adopted(bound, "41", ResourceKind.INSTANCE)
    before = _others(bound.root)
    assert before["resource"]
    done = blacklist_machine(bound.root, MACHINE, _now, "slow")
    entry = BlacklistEntry(machine=MACHINE, added_at=42, reason="slow")
    assert (done.added, done.entry, entry.added_by) == (True, entry, AddedBy.OPERATOR)
    again = blacklist_machine(bound.root, MACHINE, _now, "other")
    assert (again.added, again.entry) == (False, entry)
    assert read_blacklist(bound.root) == BlacklistListing((entry,))
    assert read_blacklist(bound.root, text="x") == BlacklistListing((), 1)
    assert _others(bound.root) == before
    assert unblacklist_machine(bound.root, MACHINE)
    assert not unblacklist_machine(bound.root, MACHINE)


def test_without_records_nothing_is_created(tmp_path: Path) -> None:
    root = tmp_path / "state"
    assert read_blacklist(root) == BlacklistListing(has_records=False)
    with pytest.raises(NoRecordsError):
        blacklist_machine(root, MACHINE, _now)
    with pytest.raises(NoRecordsError):
        unblacklist_machine(root, MACHINE)
    with pytest.raises(ValueError, match="cannot be blank"):
        blacklist_machine(root, MACHINE, _now, " ")
    assert not root.exists()


def test_a_backup_keeps_the_entry_and_recovery_refuses_changes(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    root = place.bound.root
    entry = blacklist_machine(root, MACHINE, _now).entry
    saved = backup(place)
    assert unblacklist_machine(root, MACHINE)
    restore_over(tmp_path, place, saved)
    refusal = "Restoration recovery is active; resolve blockers and resume"
    with pytest.raises(StateError, match=refusal):
        unblacklist_machine(root, MACHINE)
    with pytest.raises(StateError, match=refusal):
        blacklist_machine(root, Machine("vast", 8), _now)
    assert read_blacklist(root) == BlacklistListing((entry,))
