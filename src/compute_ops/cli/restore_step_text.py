#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_blocker_text to spell the next steps.
"""Each step points to a blocker's source; none releases it by restoring."""

from typing import TYPE_CHECKING

from compute_ops.cli.restore_console_text import CONSOLE_CHECKS
from compute_ops.cli.restore_unpriced_text import UNPRICED
from compute_ops.core.recovery.preflight_step_types import StepKind
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_step_types import Step

_NAME = DEFAULT_TOOL_IDENTITY.command_name


def _instance_step(target: str | None) -> list[str]:
    """Separate a listed instance from one the provider does not show."""
    return [
        f"Next: check instance {target} in the Vast console.",
        (
            f"  If it is listed: {_NAME} destroy-instance {target} removes it; during "
            f"a restoration recovery, {_NAME} adopt --instance {target} keeps it."
        ),
        (
            "  If it is not listed: a restore that loses its record stays refused, "
            "and a pending recovery stays blocked until it is seen or you discard "
            f"the record with {_NAME} forget --instance {target}, which does not "
            "prove that the instance is gone."
        ),
        (
            f"  One never shown also leaves that state when {_NAME} destroy-instance "
            f"{target} is acknowledged and a key that sees every instance gets a "
            "complete list without it."
        ),
    ]


def _forgotten_step(target: str | None) -> list[str]:
    """Say how a forgotten instance stops being one that a restore must keep."""
    return [
        f"Next: check instance {target} in the Vast console.",
        (
            f"  If it is listed: {_NAME} adopt --instance {target} keeps it, or "
            f"{_NAME} destroy-instance {target} removes it."
        ),
        (
            "  If it is not listed: only a backup that holds its rental attempt "
            "can be restored over this state."
        ),
    ]


def step_lines(step: Step) -> list[str]:
    """Spell one safe next step as commands or choices."""
    if step.kind is StepKind.SETTLE_ATTEMPT:
        return [f"Next: {_NAME} forget --rental-attempt {step.argument}"]
    check = CONSOLE_CHECKS.get(step.kind) or UNPRICED.get(step.kind)
    if check is not None:
        return check(step.argument)
    if step.kind is StepKind.RESOLVE_INSTANCE:
        return _instance_step(step.argument)
    if step.kind is StepKind.RESOLVE_FORGOTTEN:
        return _forgotten_step(step.argument)
    if step.kind is StepKind.RESOLVE_VOLUME:
        return [f"Next: {_NAME} destroy-volume {step.argument}"]
    return ["Or restore a backup that preserves this evidence."]
