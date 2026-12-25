#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_step_text to spell the console checks.
"""No command releases what these point at, so each sends to the console."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_step_types import StepKind
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

_NAME = DEFAULT_TOOL_IDENTITY.command_name


def _instance_creation(attempt_id: str | None) -> list[str]:
    """Point at the console when the instance attempt's record cannot be read."""
    return [
        (
            "Next: check the Vast console for an instance whose name or label ends "
            f"in {attempt_id}; it may be billing."
        ),
        f"  {_NAME} cannot release this creation, because its record cannot be read.",
    ]


def _volume_creation(attempt_id: str | None) -> list[str]:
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


def _unknown_creation(attempt_id: str | None) -> list[str]:
    """Point at the console when the requested kind cannot be read."""
    return [
        (
            "Next: check the Vast console for an instance or volume whose name or "
            f"label ends in {attempt_id}; it may be billing."
        ),
        "  Its record cannot be read, so it is not known which kind was requested.",
    ]


def _unreadable_instance(target: str | None) -> list[str]:
    """Point at the console for a created instance whose record cannot be read."""
    return [
        f"Next: check instance {target} in the Vast console; it may be billing.",
        "  If it is listed and not needed, destroy it there.",
        (f"  {_NAME} cannot destroy or forget it, because its record cannot be read."),
    ]


def _damaged_instance(target: str | None) -> list[str]:
    """Point at the console for an instance whose saved records disagree."""
    return [
        f"Next: check instance {target} in the Vast console; it may be billing.",
        "  If it is listed and not needed, destroy it there.",
        (
            f"  {_NAME} cannot destroy, keep or forget it, because its saved records "
            "do not fit together."
        ),
    ]


CONSOLE_CHECKS: Final[Mapping[StepKind, Callable[[str | None], list[str]]]] = {
    StepKind.CHECK_INSTANCE_CREATION: _instance_creation,
    StepKind.CHECK_VOLUME_CREATION: _volume_creation,
    StepKind.CHECK_UNKNOWN_CREATION: _unknown_creation,
    StepKind.CHECK_UNREADABLE_INSTANCE: _unreadable_instance,
    StepKind.CHECK_DAMAGED_INSTANCE: _damaged_instance,
}
