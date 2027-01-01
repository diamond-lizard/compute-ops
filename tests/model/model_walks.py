#!/usr/bin/env python3
# Walk fixed rental sequences which reach creation and cleanup, with make check-model.
"""Random runs only count what they reach; these require it."""

from typing import TYPE_CHECKING

from model_walk_support import cleaned, rented, walking

if TYPE_CHECKING:
    from pathlib import Path

VOLUME = ("volume", "101")
INSTANCE = ("instance", "101")


def test_fresh_cleanup_deletes_its_volume_and_nothing_is_repeated(
    tmp_path: Path,
) -> None:
    with walking(tmp_path) as machine:
        cleaned(machine, "fresh", "ok", "lost-never")
        assert machine.site.world.sends == [("cleanup", VOLUME)]
        rented(machine, "plain", "ok")
        machine.replay()
        assert len(machine.site.ledger.labels) == 2
        assert {"rent refused", "replay refused"} <= set(machine.site.seen)


def test_cleanup_leaves_a_pre_existing_volume(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        machine.outside(kind="volume")
        machine.adopt(pick=0)
        cleaned(machine, "existing", "ok")
        assert machine.site.world.sends == [("cleanup", ("instance", "102"))]
        assert VOLUME in machine.site.world.live
        assert "adopted" in machine.site.seen


def test_restarts_never_give_cleanup_its_tries_back(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        cleaned(machine, "plain", "ok", fault="before")
        for fault in ("before", "stuck", ""):
            machine.clean(fault=fault)
            machine.safe()
        assert len(machine.site.world.sends) == 3
        assert machine.site.ledger.cleanup == {INSTANCE: 3}


def test_a_lost_reply_is_found_by_its_label(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        rented(machine, "plain", "lost-visible")
        assert not machine.site.ledger.uncertain
        assert "create lost-visible" in machine.site.seen


def test_a_killed_create_is_cleaned_up_once_it_appears(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        rented(machine, "plain", "killed")
        rented(machine, "plain", "ok")
        assert len(machine.site.ledger.labels) == 1
        machine.reveal(pick=0)
        machine.clean(fault="")
        assert machine.site.world.sends == [("cleanup", INSTANCE)]
        assert not machine.site.ledger.uncertain


def test_a_backup_which_lacks_an_uncertain_create_is_refused(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        machine.backup()
        rented(machine, "plain", "lost-never")
        machine.restore(pick=0)
        assert "restore refused" in machine.site.seen
        assert "restored" not in machine.site.seen


def test_a_restored_uncertain_create_is_kept_by_adoption(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        rented(machine, "plain", "lost-hidden")
        machine.backup()
        machine.restore(pick=0)
        machine.safe()
        machine.reveal(pick=0)
        machine.adopt(pick=0)
        machine.safe()
        machine.complete()
        assert not machine.site.ledger.uncertain
        assert {"adopted in recovery", "recovery completed"} <= set(machine.site.seen)
        assert not machine.site.world.sends
