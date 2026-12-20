#!/usr/bin/env python3
# Exercise lock-backed late arrivals and restored state with make pytest.
"""Continuation cannot replay creation or inherit a restored deletion budget."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, identified, prepared
from deletion_support import DISK, LIVE
from installation_support import install, restore_copy
from operation_support import busy, decision, destroy, start, update
from state_support import ACCOUNT

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.confirmation import confirm
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.operations import begin, resume
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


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
    restore_copy(tmp_path, previous.expected)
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
    with installation(tmp_path) as tree, snapshot(tree) as db:
        rows = db.execute("SELECT action FROM restoration_action ORDER BY revision")
        assert [row[0] for row in rows] == ["authorize", "charge", "outcome"]
