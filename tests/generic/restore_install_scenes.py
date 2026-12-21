#!/usr/bin/env python3
# Build outgoing states that raise each separate restoration question.
"""Each scene is a real installation under ``tmp_path / "state"``."""

from typing import TYPE_CHECKING

from installation_support import install
from restore_install_script import OTHER, Accounts, Script
from restore_install_support import Setup, run
from restore_stage_fixtures import consistent
from state_support import ACCOUNT

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path

    from restore_install_script import Reply
    from restore_verify_support import Fixture

    from compute_ops.core.recovery.install_results import InstallResult
    from compute_ops.core.state.transactions import Stamp


def plain(tmp_path: Path) -> Stamp:
    """Install a bound installation holding nothing at risk."""
    return install(tmp_path / "state")


def other(tmp_path: Path) -> Stamp:
    """Install a bound installation on a different account than the backup's."""
    return install(tmp_path / "state", OTHER)


def gapped(tmp_path: Path) -> Stamp:
    """Install, then lose the database file: unknown outgoing exposure."""
    first = install(tmp_path / "state")
    (tmp_path / "state" / "active" / DATABASE).unlink()
    return first


def gated(tmp_path: Path, fx: Fixture) -> InstallResult:
    """Restore once so the destination holds an incomplete recovery."""
    plain(tmp_path)
    return run(tmp_path, fx, Script(tmp_path / "state"))


def away(tmp_path: Path) -> None:
    """Move the active tree aside, as another process could between prompts."""
    (tmp_path / "state" / "active").rename(tmp_path / "away")


LATER = VerifiedAccount(ACCOUNT.provider, ACCOUNT.account_id, ACCOUNT.verified_at + 7)
WRONG = VerifiedAccount("vast", "0003:else", ACCOUNT.verified_at)
OUTAGE = ProviderFailure(FailureCause.NETWORK)


def cross(
    tmp_path: Path, replies: list[Reply], script: Script | None = None
) -> tuple[InstallResult, Script, Accounts, Stamp]:
    """Restore a backup over an installation on a different account."""
    fx = consistent(tmp_path)
    first = other(tmp_path)
    accounts = Accounts(replies)
    ask = Script(tmp_path / "state") if script is None else script
    result = run(tmp_path, fx, ask, Setup(accounts=accounts))
    return result, ask, accounts, first
