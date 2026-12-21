#!/usr/bin/env python3
# Only an explicit true consents, and never past a known blocker.
"""Each separate question is asked in order and declining any one stops there."""

from typing import TYPE_CHECKING

import pytest
from restore_install_scenes import gapped, other, plain
from restore_install_script import YES, Accounts, Script
from restore_install_support import Setup, run
from restore_preflight_support import fresh_unclear
from restore_stage_fixtures import consistent
from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import Decision, RefusalKind
from compute_ops.core.recovery.install_prompts import (
    AccountPrompt,
    ProgressPrompt,
    RestorePrompt,
    UncertaintyPrompt,
)
from compute_ops.core.recovery.install_results import Declined, Refused

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

ORDER = [
    (gapped, Decision.UNCERTAINTY),
    (other, Decision.ACCOUNT_CHANGE),
    (plain, Decision.RESTORE),
]


@pytest.mark.parametrize(("scene", "decision"), ORDER)
@pytest.mark.parametrize("answer", [False, None])
def test_declining_any_question_stops_there(
    tmp_path: Path,
    scene: Callable[[Path], object],
    decision: Decision,
    *,
    answer: bool | None,
) -> None:
    fx = consistent(tmp_path)
    scene(tmp_path)
    script = Script(tmp_path / "state", answers={**YES, decision: answer})
    result = run(tmp_path, fx, script, Setup(accounts=Accounts([ACCOUNT])))
    assert result == Declined(decision=decision)
    assert script.asked[-1] is decision


def test_questions_are_asked_in_order_with_the_final_one_last(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    gapped(tmp_path)
    script = Script(tmp_path / "state")
    run(tmp_path, fx, script)
    assert script.asked == [Decision.UNCERTAINTY, Decision.RESTORE]


def test_no_acknowledgement_overrides_a_known_blocker(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    with fresh_unclear(tmp_path):
        pass
    script = Script(tmp_path / "state")
    result = run(tmp_path, fx, script)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.BLOCKED
    assert script.asked == []


type Prompt = RestorePrompt | UncertaintyPrompt | AccountPrompt | ProgressPrompt
MESSAGES: list[tuple[type[Prompt], str]] = [
    (RestorePrompt, "normal operation"),
    (UncertaintyPrompt, "billable"),
    (UncertaintyPrompt, "progress"),
    (AccountPrompt, "outgoing account"),
    (ProgressPrompt, "--resume"),
]


@pytest.mark.parametrize(("prompt", "effect"), MESSAGES)
def test_each_prompt_states_its_own_effect(prompt: type[Prompt], effect: str) -> None:
    assert effect in prompt.message
    others = {kind.message for kind, _ in MESSAGES if kind is not prompt}
    assert prompt.message not in others
