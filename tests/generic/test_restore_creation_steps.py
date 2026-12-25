#!/usr/bin/env python3
# Check the advice for a lost unresolved creation with make pytest.
"""Only an instance creation is offered the command that releases it."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, VOLUME
from restore_compare_exposure import exposure, unreadable
from restore_compare_support import attempt_id, create

from compute_ops.cli.restore_step_text import step_lines
from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_step_types import Step, StepKind
from compute_ops.core.recovery.preflight_steps import next_steps
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_types import Exposure

ID = attempt_id(1)
UNCONFIRMED, UNCLEAR = AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR
SNAPSHOT = Step(kind=StepKind.PRESERVING_SNAPSHOT, argument=None)


def readable_instance() -> Exposure:
    return exposure(creates=(create(1, INSTANCE, UNCLEAR),))


def readable_volume() -> Exposure:
    return exposure(creates=(create(1, VOLUME, UNCONFIRMED),))


def unread(
    kind: ResourceKind | None,
    status: AttemptStatus | None,
    *,
    usable: bool = False,
) -> Exposure:
    item = unreadable(1, kind, status, usable=usable)
    return exposure(unreadable_creates=(item,))


@pytest.mark.parametrize(
    ("outgoing", "after"),
    [
        (readable_instance(), (SNAPSHOT,)),
        (unread(ResourceKind.INSTANCE, UNCONFIRMED, usable=True), ()),
    ],
    ids=["readable", "unreadable-link"],
)
def test_instance_creation_is_offered_its_release(
    outgoing: Exposure, after: tuple[Step, ...]
) -> None:
    steps = next_steps(compare(outgoing, exposure()))
    assert steps == (Step(kind=StepKind.SETTLE_ATTEMPT, argument=ID), *after)
    assert step_lines(steps[0]) == [f"Next: compute-ops forget --rental-attempt {ID}"]


@pytest.mark.parametrize(
    ("outgoing", "kind", "after"),
    [
        (readable_volume(), StepKind.CHECK_VOLUME_CREATION, (SNAPSHOT,)),
        (unread(ResourceKind.VOLUME, UNCLEAR), StepKind.CHECK_VOLUME_CREATION, ()),
        (unread(None, None), StepKind.CHECK_UNKNOWN_CREATION, ()),
    ],
    ids=["readable-volume", "unreadable-volume", "unknown-kind"],
)
def test_other_creations_are_sent_to_the_console(
    outgoing: Exposure, kind: StepKind, after: tuple[Step, ...]
) -> None:
    steps = next_steps(compare(outgoing, exposure()))
    assert steps == (Step(kind=kind, argument=ID), *after)
    shown = "\n".join(line for step in steps for line in step_lines(step))
    assert "forget" not in shown
    assert ID in shown
    assert "Vast console" in shown
