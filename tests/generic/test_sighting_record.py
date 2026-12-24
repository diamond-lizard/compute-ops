#!/usr/bin/env python3
# Check that a sighting is written once and outlives restarts and records.
"""Real disposable state; a create reply alone is never a sighting."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, FRESH
from bootstrap_support import run_of
from cleanup_support import cleanup, interrupted
from deletion_support import DISK, LIVE
from destroy_recovery_support import restore
from destroy_support import site
from history_support import transfer
from pin_support import fingerprints
from rental_fixtures import running
from sighting_support import seen, seen_instance, sightings, stored, unseen
from startup_support import startup
from state_fixtures import committed
from state_support import ACCOUNT

from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.locks import writer
from compute_ops.core.state.removal import pending_disposal, retire_slot
from compute_ops.core.state.resources import Provenance

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("how", "looked_up", "counts"),
    [
        (Provenance.RENTAL, False, False),
        (Provenance.RENTAL, True, True),
        (Provenance.RECOVERED, False, True),
    ],
)
def test_a_create_reply_alone_is_unseen_but_a_lookup_match_is_not(
    tmp_path: Path, how: Provenance, *, looked_up: bool, counts: bool
) -> None:
    place = site(tmp_path)
    with running(place.bound) as execution:
        if how is Provenance.RECOVERED:
            execution.confirm("9", how)
        else:
            run_of(execution).confirm("9", looked_up=looked_up)
    assert unseen(place.bound.root) == ([] if counts else ["9"])


def test_the_first_sighting_is_kept_and_cannot_be_rewritten(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = seen_instance(place)
    seen(place, found, 99)
    assert sightings(place.bound.root) == [(7, "9")]
    with (
        writer(place.bound.root) as owner,
        pytest.raises(sqlite3.IntegrityError, match="rewrite a sighting"),
        committed(owner, ACCOUNT) as db,
    ):
        db.execute("UPDATE instance_sighting SET seen_at = 1")


def test_a_sighting_survives_backup_and_restore(tmp_path: Path) -> None:
    place = site(tmp_path)
    seen_instance(place)
    copy = backup_state(place.bound.root, fingerprints).path / NAME
    with closing(sqlite3.connect(f"{copy.as_uri()}?mode=ro", uri=True)) as db:
        assert stored(db) == [(7, "9")]
    restore(place)
    assert sightings(place.bound.root) == [(7, "9")]


def test_archiving_moves_the_sighting_with_its_attempt(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    run.pin()
    ledger, op_id = interrupted(run)
    for target in (LIVE, DISK):
        intent = cleanup(ledger, op_id, target)
        ledger.reply(ledger.charge(intent, target), Reply.DELETED)
    with snapshot(run.path) as db:
        disposal = pending_disposal(db, LIVE.identity)
        kept = stored(db)
    assert disposal is not None
    assert [native for _, native in kept] == ["0009"]
    with ledger.write() as db:
        retire_slot(db, ACCOUNT, disposal, EMPTY_PINS)
    transfer(ledger, op_id)
    with snapshot(run.path) as db:
        assert (stored(db), stored(db, "history_")) == ([], kept)
