#!/usr/bin/env python3
# Exercise lock-backed late arrivals and restored state with make pytest.
"""Continuation cannot replay creation or inherit a restored deletion budget."""

from dataclasses import replace
from pathlib import Path

import pytest
from attempt_support import FRESH, INSTANCE, identified, prepared
from deletion_support import DISK, LIVE
from installation_support import install
from operation_support import busy, decision, destroy, start, update
from state_support import ACCOUNT

from vast_engine.state.attempts import mark_unclear
from vast_engine.state.cleanup import recover_rental
from vast_engine.state.cleanup_intent import authorize_cleanup
from vast_engine.state.confirmation import confirm
from vast_engine.state.connections import connection
from vast_engine.state.database import snapshot
from vast_engine.state.delete_evidence import DeleteReport, Reply
from vast_engine.state.delete_intent import Consent
from vast_engine.state.deletions import Deletion
from vast_engine.state.dispatch import record_dispatch
from vast_engine.state.installation import installation
from vast_engine.state.locks import writer
from vast_engine.state.operation_effects import Receipt
from vast_engine.state.operation_handoff import debit, settle
from vast_engine.state.operation_ids import OperationIds
from vast_engine.state.operations import begin, resume
from vast_engine.state.recovery import RestoreReceipt
from vast_engine.state.resources import Provenance
from vast_engine.state.restoration import stage_recovery
from vast_engine.state.schema import StateError


def test_late_instance_retains_rental_lock_and_preempts_volume(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        volume = start(owner, FRESH)
        key = volume.op_id
        with update(owner) as db:
            confirm(db, ACCOUNT, identified(volume, DISK.identity.native_id, 2))
        with update(owner) as db:
            sent = record_dispatch(
                OperationIds(db, key), ACCOUNT, prepared(INSTANCE), 3
            )
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 4)
            recover_rental(db, ACCOUNT, key, 5)
    with writer(tmp_path) as owner:
        resume(owner, decision(owner, 6), key)
        found = identified(sent, LIVE.identity.native_id, 7)
        with update(owner) as db:
            confirm(db, ACCOUNT, replace(found, provenance=Provenance.RECOVERED))
        with pytest.raises(StateError, match="required order"), update(owner) as db:
            authorize_cleanup(db, ACCOUNT, key, DISK, 8)
        with update(owner) as db:
            intent = authorize_cleanup(db, ACCOUNT, key, LIVE, 9)
        assert intent.op_id == key
        assert busy(tmp_path, key)


def test_restore_requires_new_interactive_authority(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        old = destroy(owner)
        previous = decision(owner, 12)
    with (
        writer(tmp_path) as owner,
        installation(tmp_path, owner, exclusive=True) as tree,
        connection(tree.path, tree) as db,
    ):
        stage_recovery(db, previous.expected, RestoreReceipt("copy", 100))
    with writer(tmp_path) as owner:
        fresh = decision(owner, 101)
        with pytest.raises(StateError, match="current installation"):
            resume(owner, fresh, old.op_id)
        live = replace(LIVE, interactive_at=fresh.expected)
        new = begin(owner, fresh, Consent(live, old.budget, confirmed=True))
        assert isinstance(new, Deletion)
        assert new.op_id != old.op_id
        charge = debit(owner, decision(owner, 102), new, live)
        result = Receipt(charge, DeleteReport(Reply.DELETED))
        settle(owner, decision(owner, 103), result)
    with installation(tmp_path) as tree, snapshot(tree.path) as db:
        rows = db.execute("SELECT action FROM restoration_action ORDER BY revision")
        assert [row[0] for row in rows] == ["authorize", "charge", "outcome"]
