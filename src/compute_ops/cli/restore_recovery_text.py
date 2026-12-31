#!/usr/bin/env python3
# Imported to show findings in prompts and the outcome of an assessment.
"""Recovery that stays active is shown prominently with the way to resume."""

import shlex
from typing import TYPE_CHECKING

from compute_ops.cli.damaged_record_text import RECOVERY_STOPPED
from compute_ops.cli.restore_preview_text import charge_line
from compute_ops.cli.restore_release_text import release_lines
from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.preflight_charges import quote_charges
from compute_ops.core.reports.report_markdown_costs import rate_text
from compute_ops.maintenance import (
    NoRecovery,
    RecoveryComplete,
    RecoverySuperseded,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.maintenance import Finding, RecoveryPending, ResumeResult


def _named(found: Finding) -> str:
    ref = None if found.ref is None else qualified(found.ref)
    kind = None if found.kind is None else found.kind.value
    parts = (
        None if ref else found.provider,
        kind,
        ref,
        found.label,
        found.attempt_id,
        found.operation_id,
        found.pin_name,
        found.detail,
    )
    return " ".join([f"- {found.code.value}:", *(part for part in parts if part)])


def _finding(found: Finding) -> Iterator[str]:
    yield _named(found)
    yield from release_lines(found)
    if found.may_take_effect:
        yield "  an earlier delete may still take effect"
    if found.size_gb is not None:
        yield f"  size: {found.size_gb} GiB"
    if found.terms is not None:
        label = found.label or "this target"
        yield from map(charge_line, quote_charges(label, found.terms))
    if found.rate is not None:
        yield f"  current rate: {rate_text(found.rate)}"
    if found.bandwidth is not None:
        inbound = rate_text(found.bandwidth.inbound)
        outbound = rate_text(found.bandwidth.outbound)
        yield f"  current traffic rates: in {inbound}, out {outbound}"


def finding_lines(findings: tuple[Finding, ...]) -> list[str]:
    """Show each finding with its evidence and possible charges."""
    return [line for found in findings for line in _finding(found)]


def command_lines(commands: tuple[tuple[str, ...], ...]) -> list[str]:
    """Quote suggested commands so that they can be copied."""
    return [f"Record not listed: {shlex.join(command)}" for command in commands]


def _pending(found: RecoveryPending) -> list[str]:
    limit = None if found.recovery is None else found.recovery.inspection_gap
    noted = [] if limit is None else [f"Outgoing state was not fully read: {limit}"]
    shown = dict.fromkeys((*found.blockers, *found.findings))
    step = found.next_step
    return [
        f"RECOVERY MODE IS ACTIVE ({found.stop.value}): {found.reason}",
        "The backup is already installed; do not install it again.",
        *finding_lines(tuple(shown)),
        *noted,
        *command_lines(found.forget_commands),
        f"Next: {shlex.join(step)}" if step else RECOVERY_STOPPED,
    ]


def recovery_lines(found: ResumeResult) -> list[str]:
    """Describe where the recovery gate stands."""
    if isinstance(found, NoRecovery):
        return [found.reason]
    if isinstance(found, RecoverySuperseded):
        return [
            "Another restoration replaced the one being assessed.",
            f"Next: {shlex.join(found.next_step)}",
        ]
    if not isinstance(found, RecoveryComplete):
        return _pending(found)
    limit = found.inspection_gap
    noted = [] if limit is None else [f"Outgoing state was not fully read: {limit}"]
    accepted = finding_lines(found.acknowledged)
    return ["Recovery is complete.", *accepted, *noted]
