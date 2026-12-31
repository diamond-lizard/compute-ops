#!/usr/bin/env python3
# Check the advice beside an unreadable creation with make pytest.
"""A command is suggested only where the creation's own record was read."""

from dataclasses import replace

import pytest
from attempt_support import INSTANCE
from restore_compare_exposure import exposure, unreadable
from restore_compare_support import PROVIDER, attempt_id, create

from compute_ops.cli.restore_step_text import step_lines
from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_step_types import Step, StepKind
from compute_ops.core.recovery.preflight_steps import next_steps
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind

ID, TARGET = attempt_id(1), f"{PROVIDER}:9"
UNCLEAR, CONFIRMED = AttemptStatus.UNCLEAR, AttemptStatus.CONFIRMED


@pytest.mark.parametrize(
    ("status", "usable", "kind", "argument"),
    [
        (UNCLEAR, True, StepKind.SETTLE_ATTEMPT, ID),
        (UNCLEAR, False, StepKind.CHECK_INSTANCE_CREATION, ID),
        (CONFIRMED, True, StepKind.RESOLVE_INSTANCE, TARGET),
        (CONFIRMED, False, StepKind.CHECK_UNREADABLE_INSTANCE, TARGET),
    ],
)
def test_only_a_readable_record_is_offered_commands(
    status: AttemptStatus, *, usable: bool, kind: StepKind, argument: str
) -> None:
    item = unreadable(1, ResourceKind.INSTANCE, status, usable=usable)
    outgoing = exposure(unreadable_creates=(replace(item, result_id="9"),))
    steps = next_steps(compare(outgoing, exposure()))
    assert steps == (Step(kind=kind, argument=argument),)


@pytest.mark.parametrize(
    ("step", "lines"),
    [
        (
            Step(kind=StepKind.CHECK_INSTANCE_CREATION, argument=ID),
            [
                (
                    "Next: check the Vast console for an instance whose name or "
                    f"label ends in _{ID[-8:]}; it may be billing."
                ),
                (
                    "  compute-ops cannot release this creation, because its "
                    "record cannot be read."
                ),
            ],
        ),
        (
            Step(kind=StepKind.CHECK_UNREADABLE_INSTANCE, argument=TARGET),
            [
                (
                    f"Next: check instance {TARGET} in the Vast console; it may "
                    "be billing."
                ),
                "  If it is listed and not needed, destroy it there.",
                (
                    "  compute-ops cannot destroy or forget it, because its record "
                    "cannot be read."
                ),
            ],
        ),
    ],
    ids=["creation", "instance"],
)
def test_an_unreadable_record_is_sent_to_the_console(
    step: Step, lines: list[str]
) -> None:
    assert step_lines(step) == lines


def test_a_readable_loss_beside_an_unreadable_one_gets_no_snapshot() -> None:
    item = unreadable(2, ResourceKind.INSTANCE, UNCLEAR)
    readable = create(1, INSTANCE, UNCLEAR)
    outgoing = exposure(creates=(readable,), unreadable_creates=(item,))
    assert next_steps(compare(outgoing, exposure())) == (
        Step(kind=StepKind.SETTLE_ATTEMPT, argument=ID),
        Step(kind=StepKind.CHECK_INSTANCE_CREATION, argument=attempt_id(2)),
    )
