#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_step_text: only a saved price is damaged.
"""Each sends to the console first, then names the command which still works."""

from functools import partial
from typing import TYPE_CHECKING, Final

from compute_ops.core.labels import SUFFIX_LENGTH
from compute_ops.core.recovery.preflight_step_types import StepKind
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

_NAME = DEFAULT_TOOL_IDENTITY.command_name


def _release(sought: str, attempt_id: str | None) -> list[str]:
    """Name the release of an attempt of which only a price is damaged."""
    ending = str(attempt_id)[-SUFFIX_LENGTH:]
    return [
        (
            f"Next: check the Vast console for {sought} whose name or label ends "
            f"in _{ending}; it may be billing."
        ),
        (
            "  Only a saved price of this creation is damaged. Then run "
            f"{_NAME} forget --rental-attempt {attempt_id}, and restore again."
        ),
    ]


def _destroy(target: str | None) -> list[str]:
    """Name the destruction of an instance of which only a price is damaged."""
    return [
        f"Next: check instance {target} in the Vast console; it may be billing.",
        (
            "  Only a saved price of its creation is damaged. If it is not needed, "
            f"run {_NAME} destroy-instance {target}, and restore again."
        ),
    ]


def _destroy_forgotten(target: str | None) -> list[str]:
    """Say what ends a forgotten instance of which only a price is damaged."""
    return [
        f"Next: check instance {target} in the Vast console; it may be billing.",
        (
            "  Only a saved price of its creation is damaged, and its record was "
            "forgotten."
        ),
        (
            f"  If Vast lists it: {_NAME} destroy-instance {target} removes it, or "
            f"{_NAME} adopt --instance {target} keeps it; then restore again."
        ),
        (
            "  While Vast does not list it, no command here ends this, and no "
            "backup is accepted over this state."
        ),
    ]


UNPRICED: Final[Mapping[StepKind, Callable[[str | None], list[str]]]] = {
    StepKind.SETTLE_UNPRICED_VOLUME: partial(_release, "a volume"),
    StepKind.SETTLE_UNPRICED_INSTANCE: partial(_release, "an instance"),
    StepKind.DESTROY_UNPRICED_INSTANCE: _destroy,
    StepKind.DESTROY_UNPRICED_FORGOTTEN: _destroy_forgotten,
}
