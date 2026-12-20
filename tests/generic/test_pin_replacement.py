#!/usr/bin/env python3
# Exercise interrupted independent endpoint changes with make pytest.
"""An unchanged original file can resolve an interrupted replacement, not trust it."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import LIVE, Ledger
from recovery_support import assessment, install, resolution
from startup_support import startup
from state_support import ACCOUNT

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_evidence import PinFile, PinRequest
from compute_ops.core.state.pin_settlement import abandon_replacement
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import host_key, pending_pin, usable_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_unchanged_file_unblocks_recovery_without_granting_new_trust(
    tmp_path: Path,
) -> None:
    run = startup(tmp_path)
    run.ssh()
    original = run.pin()
    ledger = Ledger(run.path, run.owner)
    install(ledger)
    new = replace(run.target, endpoint="new.invalid:22")
    request = PinRequest(new, expected_fingerprint="verified")
    with resolution(ledger, Action.PIN, LIVE) as db:
        begin_pin(db, ACCOUNT, request, original, 101)
    before = assessment(ledger, "endpoint changed")
    with snapshot(run.path) as db:
        intent = pending_pin(db, new.slot)
        assert intent is not None
        saved = host_key(db, new.slot)
        facts = readiness(db, run.attempt_id)
        assert not usable_pin(db, ACCOUNT, run.target, original)
    with (
        connection(run.path, run.owner) as db,
        pytest.raises(StateError, match="Unfinished"),
    ):
        complete_recovery(db, before, 102, acknowledged=before)
    with resolution(ledger, Action.PIN, LIVE) as db:
        abandon_replacement(db, ACCOUNT, intent, original)
    with snapshot(run.path) as db:
        assert pending_pin(db, new.slot) is None
        assert host_key(db, new.slot) == saved
        assert readiness(db, run.attempt_id) == facts
        assert usable_pin(db, ACCOUNT, run.target, original)
        assert not usable_pin(db, ACCOUNT, new, PinFile(new, "verified"))
        assert require_recovery(db).current.revision == before.observed.revision + 1
    current = assessment(ledger, "endpoint changed")
    with connection(run.path, run.owner) as db:
        complete_recovery(db, current, 104, acknowledged=current)
