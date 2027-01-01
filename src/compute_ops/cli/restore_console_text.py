#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_step_text to spell the console checks.
"""Each sends to the console first; a command follows only where one still works."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.labels import SUFFIX_LENGTH
from compute_ops.core.recovery.preflight_step_types import StepKind
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

_NAME = DEFAULT_TOOL_IDENTITY.command_name


def _ending(attempt_id: str | None) -> str:
    """Give the part of the attempt ID which the resource's name ends in."""
    return str(attempt_id)[-SUFFIX_LENGTH:]


def _unread_creation(sought: str, attempt_id: str | None) -> list[str]:
    """Point at the console when the attempt's own record cannot be read."""
    return [
        (
            f"Next: check the Vast console for {sought} whose name or label ends "
            f"in _{_ending(attempt_id)}; it may be billing."
        ),
        f"  {_NAME} cannot release this creation, because its record cannot be read.",
    ]


def _instance_creation(attempt_id: str | None) -> list[str]:
    """Point at the console when the instance attempt's record cannot be read."""
    return _unread_creation("an instance", attempt_id)


def _volume_creation(attempt_id: str | None) -> list[str]:
    """Point at the console when the volume attempt's record cannot be read."""
    return _unread_creation("a volume", attempt_id)


def _unpriced_volume(attempt_id: str | None) -> list[str]:
    """Name the release of a volume attempt of which only a price is damaged."""
    return [
        _unread_creation("a volume", attempt_id)[0],
        (
            "  Only a saved price of this creation is damaged. Then run "
            f"{_NAME} forget --rental-attempt {attempt_id}, and restore again."
        ),
    ]


def _unknown_creation(attempt_id: str | None) -> list[str]:
    """Point at the console when the requested kind cannot be read."""
    return [
        (
            "Next: check the Vast console for an instance or volume whose name or "
            f"label ends in _{_ending(attempt_id)}; it may be billing."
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
            f"  {_NAME} cannot destroy or keep it, because its saved records do not "
            "fit together."
        ),
        (
            f"  Once the console is checked, {_NAME} forget --instance {target} "
            "--force discards its records, which does not prove that it is gone."
        ),
        "  If that ID leads to two instances, the command says which ID to use.",
    ]


CONSOLE_CHECKS: Final[Mapping[StepKind, Callable[[str | None], list[str]]]] = {
    StepKind.CHECK_INSTANCE_CREATION: _instance_creation,
    StepKind.CHECK_VOLUME_CREATION: _volume_creation,
    StepKind.SETTLE_UNPRICED_VOLUME: _unpriced_volume,
    StepKind.CHECK_UNKNOWN_CREATION: _unknown_creation,
    StepKind.CHECK_UNREADABLE_INSTANCE: _unreadable_instance,
    StepKind.CHECK_DAMAGED_INSTANCE: _damaged_instance,
}
