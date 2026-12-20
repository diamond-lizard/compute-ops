#!/usr/bin/env python3
# Check accepted terms and attachments from current and archived attempts.
"""Archival and manual records must neither lose terms nor invent them."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, FRESH, INSTANCE, POLICY, VOLUME
from cleanup_support import cleanup, interrupted
from deletion_support import DISK, LIVE
from history_support import transfer
from startup_support import startup
from state_support import ACCOUNT

from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.removal import pending_disposal, retire_slot
from compute_ops.core.state.resources import Observation, Resource, Target, recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_reads import accepted_terms, attached_volume
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_current_terms_and_attached_volume(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    with snapshot(run.path) as db:
        instance = recorded(db, LIVE.identity, ResourceKind.INSTANCE)
        disk = recorded(db, DISK.identity, ResourceKind.VOLUME)
        assert instance is not None
        assert disk is not None
        assert accepted_terms(db, instance) == INSTANCE
        assert accepted_terms(db, disk) == VOLUME
        assert attached_volume(db, run.attempt_id) == DISK.identity


def test_rental_without_a_volume_has_none_attached(tmp_path: Path) -> None:
    run = startup(tmp_path, POLICY)
    with snapshot(run.path) as db:
        assert attached_volume(db, run.attempt_id) is None


def test_manual_resource_has_no_terms(tmp_path: Path) -> None:
    run = startup(tmp_path)
    target = Target(DISK.identity, DISK.kind, POLICY.prefix + "_" + "a" * 32)
    with run.write() as db:
        adopt_manual(db, ACCOUNT, Observation(target, 8), POLICY.prefix)
    with snapshot(run.path) as db:
        manual = recorded(db, DISK.identity, DISK.kind)
        assert manual is not None
        assert manual.attempt_id is None
        assert accepted_terms(db, manual) is None


@pytest.mark.parametrize("damage", ["kind", "attempt"])
def test_mismatched_or_unknown_attempts_are_refused(
    tmp_path: Path, damage: str
) -> None:
    run = startup(tmp_path)
    with snapshot(run.path) as db:
        instance = recorded(db, LIVE.identity, LIVE.kind)
        assert instance is not None
        if damage == "kind":
            other = replace(instance.target, kind=DISK.kind)
            instance = replace(instance, target=other)
        else:
            instance = replace(instance, attempt_id="0" * 32)
        with pytest.raises(StateError, match="Missing accepted terms"):
            accepted_terms(db, instance)
        with pytest.raises(StateError, match="Unknown"):
            attached_volume(db, "0" * 32)


def test_archived_attempt_keeps_terms_and_attachment(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    run.pin()
    with snapshot(run.path) as db:
        instance = recorded(db, LIVE.identity, LIVE.kind)
    assert isinstance(instance, Resource)
    ledger, op_id = interrupted(run)
    for target in (LIVE, DISK):
        intent = cleanup(ledger, op_id, target)
        ledger.reply(ledger.charge(intent, target), Reply.DELETED)
    with snapshot(run.path) as db:
        disposal = pending_disposal(db, LIVE.identity)
    assert disposal is not None
    with ledger.write() as db:
        retire_slot(db, ACCOUNT, disposal, EMPTY_PINS)
    transfer(ledger, op_id)
    with snapshot(run.path) as db:
        assert db.execute("SELECT count(*) FROM instance_terms").fetchone() == (0,)
        assert accepted_terms(db, instance) == INSTANCE
        assert attached_volume(db, run.attempt_id) == DISK.identity
