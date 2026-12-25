#!/usr/bin/env python3
# Check when a lost volume delete is offered a preserving backup with make pytest.
"""No backup can repeat a delete whose account is unknown."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE
from restore_compare_exposure import delete, exposure
from restore_compare_support import OLD, PROVIDER, attempt_id, create

from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_step_types import Step, StepKind
from compute_ops.core.recovery.preflight_steps import next_steps
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_types import CreateExposure

READABLE = create(1, INSTANCE, AttemptStatus.UNCLEAR)
SETTLE = Step(kind=StepKind.SETTLE_ATTEMPT, argument=attempt_id(1))
VOLUME_DELETE = Step(kind=StepKind.RESOLVE_VOLUME, argument=f"{PROVIDER}:vol-3")
SNAPSHOT = Step(kind=StepKind.PRESERVING_SNAPSHOT, argument=None)


@pytest.mark.parametrize(
    ("account", "creates", "steps"),
    [
        (None, (), (VOLUME_DELETE,)),
        (None, (READABLE,), (SETTLE, VOLUME_DELETE)),
        (OLD, (), (VOLUME_DELETE, SNAPSHOT)),
    ],
    ids=["no-account", "no-account-beside-a-loss", "known-account"],
)
def test_a_delete_without_an_account_gets_no_snapshot(
    account: str | None,
    creates: tuple[CreateExposure, ...],
    steps: tuple[Step, ...],
) -> None:
    outgoing = exposure(creates=creates, deletes=(delete(3, account),))
    assert next_steps(compare(outgoing, exposure())) == steps
