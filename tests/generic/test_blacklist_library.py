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
    Addition,
    BlacklistEntry,
    BlacklistListing,
    Machine,
    MachineIds,
    blacklist_machines,
    read_blacklist,
    unblacklist_machines,
)
from compute_ops.types import NoRecordsError, ResourceKind, StateError

if TYPE_CHECKING:
    from pathlib import Path

ONE = MachineIds.of(7)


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
    done = blacklist_machines(bound.root, "vast", ONE, _now, "slow")
    entry = BlacklistEntry(machine=Machine("vast", 7), added_at=42, reason="slow")
    assert (done, entry.added_by) == (Addition((entry,), ()), AddedBy.OPERATOR)
    again = blacklist_machines(bound.root, "vast", ONE, _now, "other")
    assert again == Addition((), (entry,))
    assert read_blacklist(bound.root) == BlacklistListing((entry,))
    assert read_blacklist(bound.root, text="x") == BlacklistListing((), 1)
    assert _others(bound.root) == before
    assert unblacklist_machines(bound.root, "vast", ONE) == 1
    assert unblacklist_machines(bound.root, "vast", ONE) == 0


def test_without_records_nothing_is_created(tmp_path: Path) -> None:
    root = tmp_path / "state"
    assert read_blacklist(root) == BlacklistListing(has_records=False)
    with pytest.raises(NoRecordsError):
        blacklist_machines(root, "vast", ONE, _now)
    with pytest.raises(NoRecordsError):
        unblacklist_machines(root, "vast", ONE)
    with pytest.raises(ValueError, match="cannot be blank"):
        blacklist_machines(root, "vast", ONE, _now, " ")
    with pytest.raises(ValueError, match="colon"):
        blacklist_machines(root, "a:b", ONE, _now)
    with pytest.raises(ValueError, match="colon"):
        unblacklist_machines(root, "a:b", ONE)
    assert not root.exists()


def test_a_backup_keeps_the_entry_and_recovery_refuses_changes(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    root = place.bound.root
    [entry] = blacklist_machines(root, "vast", ONE, _now).added
    saved = backup(place)
    assert unblacklist_machines(root, "vast", ONE) == 1
    restore_over(tmp_path, place, saved)
    refusal = "Restoration recovery is active; resolve blockers and resume"
    with pytest.raises(StateError, match=refusal):
        unblacklist_machines(root, "vast", ONE)
    with pytest.raises(StateError, match=refusal):
        blacklist_machines(root, "vast", MachineIds.of(8), _now)
    assert read_blacklist(root) == BlacklistListing((entry,))
