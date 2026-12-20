#!/usr/bin/env python3
# Test both narrow retention paths and interruption rollback with make pytest.
"""An operator may retain historical work without inventing terms or readiness."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, identified, prepared
from deletion_support import LIVE, Ledger, empty_ledger
from recovery_support import assessment, install
from startup_support import startup
from state_support import ACCOUNT, new_id, observed

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.pins import host_key
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.resources import Provenance, recorded
from compute_ops.core.state.retention import Retention, retain
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_restored_attempt_requires_a_unique_confirmed_target(
    tmp_path: Path, policy: Rental, quote: Quote
) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        old = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 1)
    live = identified(old, "007", 102).observation
    decision = Retention(old.attempt_id, live.target, (live,), confirmed=True)
    original = observed(ledger.path)
    with connection(ledger.path, ledger.owner) as db, pytest.raises(StateError):
        retain(db, original, ACCOUNT, decision)
    gate = install(ledger)
    check = assessment(ledger)
    with (
        connection(ledger.path, ledger.owner) as db,
        pytest.raises(StateError, match="unresolved"),
    ):
        complete_recovery(db, check, 101)
    for wrong in (
        replace(decision, confirmed=False),
        replace(decision, matches=()),
        replace(decision, matches=(live, live)),
        replace(decision, selected=replace(live.target, label="changed")),
    ):
        with (
            connection(ledger.path, ledger.owner) as db,
            pytest.raises(StateError, match="exact"),
        ):
            retain(db, gate.current, ACCOUNT, wrong)
    with connection(ledger.path, ledger.owner) as db:
        assert unresolved(db) == (old.attempt_id,)
        retained = retain(db, gate.current, ACCOUNT, decision)
    assert retained.provenance is Provenance.RESTORED
    with snapshot(ledger.path) as db:
        result = read_attempt(db, old.attempt_id)
        assert result.result_id == "007"
        assert result.quote == quote
        assert not unresolved(db)
        assert require_recovery(db).current != gate.current
        if retained.slot is not None:
            assert host_key(db, retained.slot) is None
            assert not readiness(db, old.attempt_id).ready


def test_incomplete_record_preserves_all_historical_evidence(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    ledger = Ledger(run.path, run.owner)
    with snapshot(run.path) as db:
        prior = recorded(db, LIVE.identity, LIVE.kind)
        facts = readiness(db, run.attempt_id)
        old = read_attempt(db, run.attempt_id)
    gate = install(ledger)
    check = assessment(ledger)
    live = identified(old, LIVE.identity.native_id, 105).observation
    decision = Retention(old.attempt_id, live.target, (live,), confirmed=True)
    with connection(run.path, run.owner) as db:
        with pytest.raises(StateError, match="readiness"):
            complete_recovery(db, check, 104)
        assert retain(db, gate.current, ACCOUNT, decision) == prior
    with snapshot(run.path) as db:
        assert readiness(db, run.attempt_id) == facts
        assert host_key(db, run.target.slot) is None
        assert require_recovery(db).current.revision == 2
