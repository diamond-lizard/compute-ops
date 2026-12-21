#!/usr/bin/env python3
# Refuse a known account change whose incoming account cannot be shown.
"""Wrong ID, missing credentials and an outage block, before and after consent."""

from typing import TYPE_CHECKING

import pytest
from restore_install_scenes import OUTAGE, WRONG, cross
from restore_install_support import ident
from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import Decision, Phase
from compute_ops.core.recovery.install_results import (
    IncomingMismatch,
    IncomingUnverified,
)
from compute_ops.providers.base.provider_failures import FailureCause

if TYPE_CHECKING:
    from pathlib import Path

    from restore_install_script import Reply

    from compute_ops.core.recovery.install_results import InstallResult


def _mismatch(phase: Phase) -> IncomingMismatch:
    found, expected = WRONG.account_id, ACCOUNT.account_id
    return IncomingMismatch(
        provider="vast", expected=expected, found=found, phase=phase
    )


def _unverified(cause: FailureCause | None, phase: Phase) -> IncomingUnverified:
    return IncomingUnverified(provider="vast", cause=cause, phase=phase)


BEFORE = Phase.BEFORE_CONSENT
AFTER = Phase.AFTER_CONSENT


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (WRONG, _mismatch(BEFORE)),
        (None, _unverified(None, BEFORE)),
        (OUTAGE, _unverified(FailureCause.NETWORK, BEFORE)),
    ],
)
def test_failure_before_consent_stops_before_any_prompt(
    tmp_path: Path, reply: Reply, expected: InstallResult
) -> None:
    result, script, accounts, first = cross(tmp_path, [reply])
    assert result == expected
    assert script.asked == []
    assert len(accounts.calls) == 1
    assert ident(tmp_path / "state") == first.installation_id


@pytest.mark.parametrize(
    ("reply", "expected"),
    [(WRONG, _mismatch(AFTER)), (OUTAGE, _unverified(FailureCause.NETWORK, AFTER))],
)
def test_failure_after_consent_leaves_the_active_tree(
    tmp_path: Path, reply: Reply, expected: InstallResult
) -> None:
    result, script, _, first = cross(tmp_path, [ACCOUNT, reply])
    assert result == expected
    assert script.asked == [Decision.ACCOUNT_CHANGE, Decision.RESTORE]
    assert ident(tmp_path / "state") == first.installation_id
    assert list((tmp_path / "state").glob("stage-*")) == []
