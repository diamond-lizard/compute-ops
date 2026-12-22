#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_result_text to explain a blocked refusal.
"""List each unresolved record replacement would lose and how to resolve it."""

from typing import TYPE_CHECKING

from compute_ops.cli.restore_preview_text import charge_line, gap_lines
from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.preflight_preview import StepKind
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_preview import Step

_NAME = DEFAULT_TOOL_IDENTITY.command_name


def _lost(found: Comparison) -> Iterator[str]:
    for lost in found.lost_creates:
        attempt = lost.old.attempt
        how = "is missing from" if lost.found is None else "differs in"
        yield (
            f"Unresolved {attempt.quote.kind.value} creation {attempt.attempt_id} "
            f"({attempt.status.value}) on {attempt.provider} account "
            f"{lost.old.account}, label {attempt.label}, {how} the backup"
        )
    for side, unreadable in (
        ("current state", found.lost_unreadable),
        ("backup", found.incoming_unreadable),
    ):
        for item in unreadable:
            yield (
                f"Unreadable unresolved attempt {item.attempt_id} in the {side}, "
                f"label {item.label or '-'}"
            )
    for delete in found.lost_deletes:
        volume = qualified(delete.old.identity)
        yield f"Uncertain delete of volume {volume} would be forgotten"


def _step(step: Step) -> str:
    if step.kind is StepKind.SETTLE_ATTEMPT:
        return f"Next: {_NAME} forget --attempt {step.argument}"
    if step.kind is StepKind.RESOLVE_VOLUME:
        return f"Next: {_NAME} destroy-volume {step.argument}"
    return "Or restore a backup that preserves this evidence."


def blocker_lines(preview: InstallPreview) -> list[str]:
    """Show blockers, possible charges and the resolutions that keep uncertainty."""
    found = preview.base.comparison
    return [
        *_lost(found),
        *gap_lines(found.incoming_gaps),
        *map(charge_line, preview.base.charges),
        *map(_step, preview.base.steps),
        "Use the same configuration for these commands.",
    ]
