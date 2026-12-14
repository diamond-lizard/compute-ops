#!/usr/bin/env python3
# Exercise interrupted independent endpoint changes with make pytest.
"""An unchanged original file can resolve an interrupted replacement, not trust it."""

from dataclasses import replace
from pathlib import Path

import pytest
from deletion_support import LIVE, Ledger
from recovery_support import assessment, install, resolution
from startup_support import startup
from state_support import ACCOUNT, SECOND, observed

from vast_engine.state.connections import connection
from vast_engine.state.database import snapshot
from vast_engine.state.pin_evidence import PinFile, PinRequest
from vast_engine.state.pin_settlement import abandon_replacement, settle_pin
from vast_engine.state.pin_writes import begin_pin
from vast_engine.state.pins import host_key, pending_pin, usable_pin
from vast_engine.state.readiness import readiness
from vast_engine.state.recovery import require_recovery
from vast_engine.state.recovery_assessment import complete_recovery
from vast_engine.state.recovery_progress import Action
from vast_engine.state.schema import StateError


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


def test_conflicts_and_stale_intents_preserve_the_new_write(tmp_path: Path) -> None:
    run = startup(tmp_path)
    with pytest.raises(StateError, match="independent"), run.write() as db:
        abandon_replacement(db, ACCOUNT, run.pending, PinFile(run.target, None))
    run.ssh()
    original = run.pin()
    changed = replace(run.target, endpoint="other.invalid:22")
    request = PinRequest(changed, expected_fingerprint="verified")
    with run.write() as db:
        old = begin_pin(db, ACCOUNT, request, original, 9)
    with run.write() as db:
        abandon_replacement(db, ACCOUNT, old, original)
    with run.write() as db:
        current = begin_pin(db, ACCOUNT, request, original, 10)
    before = observed(run.path)
    for wrong in (
        replace(original, fingerprint=None),
        replace(original, fingerprint="unrecognized"),
        replace(original, target=replace(run.target, slot=run.target.slot + 1)),
        PinFile(changed, "verified"),
    ):
        with pytest.raises(StateError, match="unchanged"), run.write() as db:
            abandon_replacement(db, ACCOUNT, current, wrong)
    with pytest.raises(StateError, match="stale"), run.write() as db:
        abandon_replacement(db, ACCOUNT, old, original)
    with pytest.raises(StateError, match="provider"), run.write() as db:
        abandon_replacement(db, SECOND, current, original)
    assert observed(run.path) == before
    file = PinFile(changed, "verified")
    with run.write() as db:
        assert pending_pin(db, changed.slot) == current
        settle_pin(db, ACCOUNT, current, file, 11)
    with snapshot(run.path) as db:
        assert usable_pin(db, ACCOUNT, changed, file)
