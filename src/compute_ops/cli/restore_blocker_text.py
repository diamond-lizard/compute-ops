#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_result_text to explain a blocked refusal.
"""List each unresolved record replacement would lose and how to resolve it."""

from typing import TYPE_CHECKING

from compute_ops.cli.restore_preview_text import charge_line, gap_lines
from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.preflight_steps import StepKind
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.preflight_compare_types import LostCreate
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_steps import Step

_NAME = DEFAULT_TOOL_IDENTITY.command_name


def _create(lost: LostCreate) -> str:
    """Name an unresolved creation, or a created instance never seen."""
    attempt, account = lost.old.attempt, lost.old.account
    how = "is missing from" if lost.found is None else "differs in"
    if attempt.status is AttemptStatus.CONFIRMED:
        return (
            f"Instance {attempt.provider}:{attempt.result_id} on account {account}, "
            f"label {attempt.label}, rental attempt {attempt.attempt_id}, was never "
            f"seen since it was created and may still be billing; it {how} the backup"
        )
    return (
        f"Unresolved {attempt.quote.kind.value} creation {attempt.attempt_id} "
        f"({attempt.status.value}) on {attempt.provider} account "
        f"{account}, label {attempt.label}, {how} the backup"
    )


def _lost(found: Comparison) -> Iterator[str]:
    yield from map(_create, found.lost_creates)
    for side, unreadable in (
        ("current state", found.lost_unreadable),
        ("backup", found.incoming_unreadable),
    ):
        for item in unreadable:
            confirmed = item.status is AttemptStatus.CONFIRMED
            # A backup's unreadable confirmed attempt may well have been seen.
            rental = "unseen rental" if side == "current state" else "rental"
            what = rental if confirmed else "unresolved"
            yield (
                f"Unreadable {what} attempt {item.attempt_id} in the {side}, "
                f"label {item.label or '-'}"
            )
    for delete in found.lost_deletes:
        volume = qualified(delete.old.identity)
        yield f"Uncertain delete of volume {volume} would be forgotten"


def _instance_step(target: str | None) -> list[str]:
    """Separate a listed instance from one the provider does not show."""
    return [
        f"Next: check instance {target} in the Vast console.",
        (
            f"  If it is listed: {_NAME} destroy-instance {target} removes it; during "
            f"a restoration recovery, {_NAME} adopt --instance {target} keeps it."
        ),
        (
            "  If it is not listed: keep the record. A restore that loses it stays "
            "refused, and a pending recovery stays blocked."
        ),
    ]


def _step(step: Step) -> list[str]:
    if step.kind is StepKind.SETTLE_ATTEMPT:
        return [f"Next: {_NAME} forget --rental-attempt {step.argument}"]
    if step.kind is StepKind.RESOLVE_INSTANCE:
        return _instance_step(step.argument)
    if step.kind is StepKind.RESOLVE_VOLUME:
        return [f"Next: {_NAME} destroy-volume {step.argument}"]
    return ["Or restore a backup that preserves this evidence."]


def blocker_lines(preview: InstallPreview) -> list[str]:
    """Show blockers, possible charges and the resolutions that keep uncertainty."""
    found = preview.base.comparison
    return [
        *_lost(found),
        *gap_lines(found.incoming_gaps),
        *map(charge_line, preview.base.charges),
        *(line for step in preview.base.steps for line in _step(step)),
        "Use the same configuration for these commands.",
    ]
