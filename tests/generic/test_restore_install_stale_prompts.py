#!/usr/bin/env python3
# Stop when the outgoing state changes during each separate prompt.
"""Each change is a real owner transaction or a real moved tree, never a raw edit."""

from typing import TYPE_CHECKING

import pytest
from resource_fixtures import adopted
from restore_install_changes import adopt_in_recovery
from restore_install_scenes import away, gapped, gated
from restore_install_script import OTHER, Accounts, Script
from restore_install_support import Setup, run
from restore_stage_fixtures import consistent
from state_fixtures import ScriptedOwner, bind
from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import Decision, Difference
from compute_ops.core.recovery.install_results import Changed
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from restore_verify_support import Fixture

CASES = [
    (Decision.UNCERTAINTY, Difference.OUTGOING),
    (Decision.ACCOUNT_CHANGE, Difference.OUTGOING),
    (Decision.PROGRESS_LOSS, Difference.PROGRESS),
    (Decision.RESTORE, Difference.OUTGOING),
]


def _scene(tmp_path: Path, decision: Decision) -> tuple[Fixture, Callable[[], None]]:
    fx = consistent(tmp_path)
    if decision is Decision.UNCERTAINTY:
        gapped(tmp_path)
        return fx, lambda: away(tmp_path)
    if decision is Decision.PROGRESS_LOSS:
        gated(tmp_path, fx)
        return fx, lambda: adopt_in_recovery(tmp_path)
    account = (
        ScriptedOwner(replies=(OTHER,)) if decision is Decision.ACCOUNT_CHANGE else None
    )
    bound = bind(tmp_path, account)

    def adopt() -> None:
        adopted(bound, "vol-9", ResourceKind.VOLUME)

    return fx, adopt


@pytest.mark.parametrize(("decision", "difference"), CASES)
def test_change_during_a_prompt_is_reported_and_nothing_is_installed(
    tmp_path: Path, decision: Decision, difference: Difference
) -> None:
    fx, change = _scene(tmp_path, decision)
    accounts = Accounts([ACCOUNT])
    root = tmp_path / "state"
    script = Script(root, hooks={decision: change})
    result = run(tmp_path, fx, script, Setup(accounts=accounts))
    assert isinstance(result, Changed)
    assert result.difference is difference
    assert script.asked.count(decision) == 1
    assert list(root.glob("stage-*")) == []
    assert len(accounts.calls) <= 1
