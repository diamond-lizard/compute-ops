#!/usr/bin/env python3
# Run independent assessment and completion guard tests with make pytest.
"""Neither repair nor acknowledgement alone grants permission to spend."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, prepared
from deletion_support import empty_ledger
from recovery_support import assessment, install
from state_support import ACCOUNT, SECOND, new_id, observed

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.recovery import pending_recovery, require_recovery
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_clean_completion_is_separate_and_cannot_be_repeated(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with snapshot(ledger.path) as db, pytest.raises(StateError, match="No incomplete"):
        require_recovery(db)
    gate = install(ledger)
    with pytest.raises(StateError, match="active"), ledger.write():
        pytest.fail("ordinary writer admitted during recovery")
    current = assessment(ledger)
    with connection(ledger.path, ledger.owner) as db:
        complete_recovery(db, current, 110)
        with pytest.raises(StateError, match="No incomplete"):
            require_recovery(db)
    assert observed(ledger.path).revision == gate.current.revision + 1
    with ledger.write() as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 111)
        assert sent.quote == INSTANCE


def test_coverage_and_account_blockers_cannot_be_waived(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    gate = install(ledger)
    current = assessment(ledger, "survivor")
    for bad in (
        replace(current, accounts=()),
        replace(current, accounts=(replace(ACCOUNT, account_id="other"),)),
        replace(current, configured=frozenset()),
        replace(current, configured=frozenset({ACCOUNT.provider, SECOND.provider})),
        replace(current, complete=False),
        replace(current, blockers=frozenset({"unknown"})),
    ):
        with connection(ledger.path, ledger.owner) as db, pytest.raises(StateError):
            complete_recovery(db, bad, 110, acknowledged=bad)
    with snapshot(ledger.path) as db:
        assert require_recovery(db) == gate


def test_changed_findings_and_reinstallation_invalidate_consent(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    install(ledger)
    first = assessment(ledger, "unknown-price")
    install(ledger)
    current = assessment(ledger, "survivor")
    with connection(ledger.path, ledger.owner) as db:
        with pytest.raises(StateError, match="Stale"):
            complete_recovery(db, first, 110, acknowledged=first)
        with pytest.raises(StateError, match="Acknowledge"):
            complete_recovery(db, current, 110)
        changed = replace(current, findings=frozenset({"different"}))
        with pytest.raises(StateError, match="changed"):
            complete_recovery(db, changed, 111, acknowledged=current)
        fresh = replace(current, accounts=(replace(ACCOUNT, verified_at=999),))
        complete_recovery(db, fresh, 112, acknowledged=current)
    with snapshot(ledger.path) as db:
        assert pending_recovery(db) is None
        row = db.execute(
            "SELECT findings_ack_at FROM restoration JOIN installation "
            "USING (installation_id)",
        ).fetchone()
        assert row == (112,)
