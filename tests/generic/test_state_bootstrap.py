#!/usr/bin/env python3
# Test interrupted bootstrap and pending intent recovery with make pytest.
"""Evidence survives reopen without converting a partial startup to success."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from startup_support import startup
from state_support import ACCOUNT, observed

from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.completion import complete_rental
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_evidence import PinFile, PinSource
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pins import host_key, pending_pin, usable_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_synced_file_repairs_pin_but_never_invents_ssh(tmp_path: Path) -> None:
    run = startup(tmp_path)
    file = PinFile(run.target, "SHA256:first")
    with snapshot(run.path) as db:
        intent = pending_pin(db, run.target.slot)
        assert intent is not None
        assert not usable_pin(db, ACCOUNT, run.target, file)
    with run.write() as db:
        settle_pin(db, ACCOUNT, intent, file, 7)
    with snapshot(run.path) as db:
        facts = readiness(db, run.attempt_id)
        assert facts.fingerprint == file.fingerprint
        assert facts.ssh_at is None
        assert not facts.ready
        saved = host_key(db, run.target.slot)
        assert saved is not None
        assert saved.source is PinSource.BOOTSTRAP
        assert pending_pin(db, run.target.slot) is None
    with pytest.raises(StateError, match="Incomplete"), run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 8)
    with pytest.raises(StateError, match="stale"), run.write() as db:
        record_ssh(db, ACCOUNT, intent, 9)


def test_wrong_file_identity_preserves_pending_intent(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    before = observed(run.path)
    for wrong in (
        replace(run.target, endpoint="other.invalid:22"),
        replace(run.target, instance=ResourceId(ACCOUNT.provider, "9")),
        replace(run.target, slot=run.target.slot + 1),
    ):
        with pytest.raises(StateError, match="does not match"), run.write() as db:
            settle_pin(db, ACCOUNT, run.pending, PinFile(wrong, "other"), 7)
    assert observed(run.path) == before
    with snapshot(run.path) as db:
        assert pending_pin(db, run.target.slot) == run.pending
        assert readiness(db, run.attempt_id).pin_at is None
    run.pin()
    with snapshot(run.path) as db:
        assert readiness(db, run.attempt_id).ready


def test_replacement_does_not_inherit_pending_authority(tmp_path: Path) -> None:
    run = startup(tmp_path)
    with connection(run.path, run.owner) as db:
        db.execute("UPDATE installation SET installation_id = ?", (uuid4().hex,))
    with pytest.raises(StateError, match="stale"):
        run.ssh()
    with pytest.raises(StateError, match="stale"):
        run.pin()
    with snapshot(run.path) as db:
        assert host_key(db, run.target.slot) is None
        assert pending_pin(db, run.target.slot) == run.pending
