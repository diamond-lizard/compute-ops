#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_blocker_text to spell the next steps.
"""Each step points to a blocker's source; none releases it by restoring."""

from compute_ops.core.recovery.preflight_steps import Step, StepKind
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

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


def _volume_creation_step(attempt_id: str | None) -> list[str]:
    """Point at the console; no command releases a volume creation."""
    return [
        (
            "Next: check the Vast console for a volume whose name or label ends in "
            f"{attempt_id}; it may be billing."
        ),
        (
            f"  {_NAME} cannot release an unresolved volume creation, because a "
            "volume listing does not prove that nothing was created."
        ),
    ]


def _unknown_creation_step(attempt_id: str | None) -> list[str]:
    """Point at the console when the requested kind cannot be read."""
    return [
        (
            "Next: check the Vast console for an instance or volume whose name or "
            f"label ends in {attempt_id}; it may be billing."
        ),
        "  Its record cannot be read, so it is not known which kind was requested.",
    ]


def _creation_step(step: Step) -> list[str]:
    """Spell the check for a creation that no command releases."""
    if step.kind is StepKind.CHECK_VOLUME_CREATION:
        return _volume_creation_step(step.argument)
    return _unknown_creation_step(step.argument)


def step_lines(step: Step) -> list[str]:
    """Spell one safe next step as commands or choices."""
    if step.kind is StepKind.SETTLE_ATTEMPT:
        return [f"Next: {_NAME} forget --rental-attempt {step.argument}"]
    if step.kind in (
        StepKind.CHECK_VOLUME_CREATION,
        StepKind.CHECK_UNKNOWN_CREATION,
    ):
        return _creation_step(step)
    if step.kind is StepKind.RESOLVE_INSTANCE:
        return _instance_step(step.argument)
    if step.kind is StepKind.RESOLVE_FORGOTTEN:
        return _forgotten_step(step.argument)
    if step.kind is StepKind.RESOLVE_VOLUME:
        return [f"Next: {_NAME} destroy-volume {step.argument}"]
    return ["Or restore a backup that preserves this evidence."]
