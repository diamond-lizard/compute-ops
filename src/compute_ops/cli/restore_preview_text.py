#!/usr/bin/env python3
# Imported by the restoration prompts and refusals to describe a preview.
"""Turn preview records into lines; callers escape them before printing."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.preflight_gap_types import GapReason
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.preflight_charges import Charge
    from compute_ops.core.recovery.preflight_gap_types import InspectionGap


def moment(microseconds: int) -> str:
    """Show an integer UTC microsecond time."""
    found = datetime.fromtimestamp(microseconds / 1_000_000, UTC)
    return found.isoformat(timespec="seconds")


def charge_line(charge: Charge) -> str:
    """Show one accepted rate; it is never a total."""
    price = f"{charge.amount} {charge.currency} per {charge.unit}"
    return f"  accepted rate for {charge.label}: {charge.item} {price}"


def scope_lines(preview: InstallPreview) -> list[str]:
    """Name the input, what is replaced and what is kept."""
    scope = preview.base.scope
    kept = ", ".join(map(str, scope.preserved)) or "no other entries exist"
    return [
        f"Backup: {scope.source}",
        f"Snapshot identity: {scope.snapshot_id}",
        f"Only this tree is deleted and replaced: {scope.destination}",
        f"Preserved: {kept}",
        "The backup's saved host keys become trusted again.",
    ]


def _gap(gap: InspectionGap) -> str:
    if gap.reason is GapReason.OLDER_SCHEMA:
        return (
            f"Cannot read the state at {gap.path}: it has an older schema. Run "
            f"'{DEFAULT_TOOL_IDENTITY.command_name} migrate-state' with the same "
            "config first, so that the restore can check what it would lose"
        )
    subject = "" if gap.subject is None else f" ({gap.subject})"
    return f"Cannot read {gap.section.value} at {gap.path}: {gap.reason.value}{subject}"


def gap_lines(gaps: tuple[InspectionGap, ...]) -> list[str]:
    """Name each unread part and why it could not be read."""
    return [_gap(gap) for gap in gaps]


def _accounts(preview: InstallPreview) -> Iterator[str]:
    for account in preview.base.accounts:
        change = account.transition
        yield (
            f"{change.provider}: account {change.outgoing} is replaced by "
            f"{change.incoming}"
        )
        for item in account.resources:
            target = item.target
            name = f"{target.kind.value} {qualified(target.identity)}"
            yield f"  stays at the provider: {name} ({target.label})"
        if not account.resources:
            yield "  no recorded resources; this is not proof that none exist"
        yield from map(charge_line, account.charges)


def account_lines(preview: InstallPreview) -> list[str]:
    """Show each account change with what is left behind on the outgoing one."""
    return list(_accounts(preview))


def progress_lines(preview: InstallPreview) -> list[str]:
    """Show the incomplete recovery and every resolution it would lose."""
    recovery = preview.progress
    if recovery is None:
        return []
    head = (
        f"Incomplete recovery of snapshot {recovery.snapshot_id}, installed "
        f"{moment(recovery.installed_at)}"
    )
    steps = [
        f"  {moment(step.at)} {step.action.value} {step.provider} {step.kind.value} "
        f"{step.native_id or step.attempt_id or step.op_id or '-'}"
        for step in preview.interventions
    ]
    return [head, *(steps or ["  no local resolutions are recorded"])]
