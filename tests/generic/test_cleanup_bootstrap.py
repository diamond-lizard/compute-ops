#!/usr/bin/env python3
# Check interrupted bootstrap at the rental recovery boundary with make pytest.
"""A missing database update is not proof that bootstrap failed."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from cleanup_support import cleanup, interrupted
from deletion_support import LIVE, Ledger
from startup_support import startup
from state_support import ACCOUNT, observed, owned

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("fingerprint", ["SHA256:first", None])
def test_recovery_waits_for_original_file_evidence(
    tmp_path: Path,
    fingerprint: str | None,
) -> None:
    run = startup(tmp_path)
    run.ssh()
    before = observed(run.path)
    with pytest.raises(StateError, match="pending bootstrap"):
        interrupted(run)
    with snapshot(run.path) as db:
        intent = pending_pin(db, run.target.slot)
        assert intent is not None
        facts = readiness(db, run.attempt_id)
        assert not facts.ready
    with pytest.raises(StateError, match="eligible"):
        cleanup(Ledger(run.path, run.owner), facts.op_id, LIVE)
    assert observed(run.path) == before
    with run.write() as db:
        settle_pin(db, ACCOUNT, intent, PinFile(run.target, fingerprint), 7)
    ledger, op_id = interrupted(run)
    with snapshot(run.path) as db:
        recovered = readiness(db, run.attempt_id)
    assert recovered.fingerprint == fingerprint
    if fingerprint is None:
        assert recovered.completed_at is None
        assert cleanup(ledger, op_id, LIVE).identity == LIVE.identity
    else:
        assert recovered.completed_at is not None
        with pytest.raises(StateError, match="eligible"):
            cleanup(ledger, op_id, LIVE)


def test_conflicting_endpoint_does_not_unlock_cleanup(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    before = observed(run.path)
    other = replace(run.target, endpoint="other.invalid:22")
    with pytest.raises(StateError, match="does not match"), run.write() as db:
        settle_pin(db, ACCOUNT, run.pending, PinFile(other, "different"), 7)
    with pytest.raises(StateError, match="pending bootstrap"):
        interrupted(run)
    assert observed(run.path) == before
    run.pin()
    interrupted(run)
    with snapshot(run.path) as db:
        assert readiness(db, run.attempt_id).completed_at is not None


def test_pin_alone_cannot_supply_missing_mount_evidence(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    ledger, op_id = interrupted(run)
    assert cleanup(ledger, op_id, LIVE).identity == LIVE.identity


def test_pending_pin_does_not_block_confirmed_disappearance(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    absent = replace(LIVE, presence=Presence.ABSENT)
    with run.write() as db:
        observe_absence(owned(db), ACCOUNT, absent, 7)
    ledger, op_id = interrupted(run)
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, op_id, LIVE)
