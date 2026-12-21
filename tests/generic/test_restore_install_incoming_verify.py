#!/usr/bin/env python3
# Verify the incoming account for a known account change, twice.
"""Before consent and again under the writer; actual IDs, never observation time."""

from typing import TYPE_CHECKING

from restore_install_scenes import LATER, cross, plain
from restore_install_script import OTHER, Accounts, Script
from restore_install_support import Setup, read_rows, run
from restore_stage_fixtures import consistent
from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Declined
from compute_ops.core.recovery.preflight_compare_types import AccountTransition
from compute_ops.core.state.recovery import AccountChange

if TYPE_CHECKING:
    from pathlib import Path

CHANGE = AccountTransition(
    provider="vast", outgoing=OTHER.account_id, incoming=ACCOUNT.account_id
)


def test_known_change_is_verified_before_and_after_consent(tmp_path: Path) -> None:
    result, script, accounts, _ = cross(tmp_path, [ACCOUNT, LATER])
    assert isinstance(result, Installed)
    assert accounts.calls == [("vast", ACCOUNT.account_id)] * 2
    assert script.asked == [Decision.ACCOUNT_CHANGE, Decision.RESTORE]
    assert script.previews[0].transitions == (CHANGE,)
    change = AccountChange(
        old_account=OTHER.account_id, incoming=LATER, acknowledged_at=1000
    )
    assert result.receipt.changes == (change,)
    assert result.receipt.installed_at == 1001
    sql = "SELECT provider, account_id FROM binding"
    assert read_rows(tmp_path / "state", sql) == [("vast", ACCOUNT.account_id)]


def test_declined_account_change_is_not_overridden(tmp_path: Path) -> None:
    script = Script(tmp_path / "state")
    script.answers[Decision.ACCOUNT_CHANGE] = None
    result, _, accounts, _ = cross(tmp_path, [ACCOUNT], script)
    assert result == Declined(decision=Decision.ACCOUNT_CHANGE)
    assert len(accounts.calls) == 1


def test_same_account_restoration_needs_no_provider_read(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    accounts = Accounts()
    result = run(tmp_path, fx, Script(tmp_path / "state"), Setup(accounts=accounts))
    assert isinstance(result, Installed)
    assert accounts.calls == []
