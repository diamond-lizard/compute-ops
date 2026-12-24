#!/usr/bin/env python3
# Define what an acknowledgement is shown and the exact follow-up commands.
"""Findings stay typed for a front end to render; commands are argument lists."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.assess_types import Code

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.assess_types import Finding
    from compute_ops.core.state.recovery import Recovery
    from compute_ops.core.tool_identity import ToolIdentity

ACKNOWLEDGE_TEXT: Final = (
    "Acknowledging leaves the listed resources and gaps as they are, and charges "
    "may continue. Nothing is deleted, adopted, cancelled or resumed, and a "
    "delete already sent may still take effect."
)


def _configured(command: tuple[str, ...], config: Path | None) -> tuple[str, ...]:
    return command if config is None else (*command, "--config-file", str(config))


def resume_command(tool: ToolIdentity, config: Path | None) -> tuple[str, ...]:
    """Reassess the installed snapshot with the selected config."""
    return _configured((tool.command_name, "restore-state", "--resume"), config)


def forget_commands(
    findings: tuple[Finding, ...], tool: ToolIdentity, config: Path | None
) -> tuple[tuple[str, ...], ...]:
    """Offer the kind-specific removal of each record not listed.

    Pass blockers too: an unseen instance is never offered for forgetting.
    """
    unseen = {(f.kind, f.ref) for f in findings if f.code is Code.UNSEEN_INSTANCE}
    gone = (
        (found.kind, found.ref)
        for found in findings
        if found.code is Code.DISAPPEARED and (found.kind, found.ref) not in unseen
    )
    name = tool.command_name
    return tuple(
        _configured((name, "forget", f"--{kind.value}", qualified(ref)), config)
        for kind, ref in gone
        if kind is not None and ref is not None
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class FindingsPrompt:
    """Ask to complete recovery despite exactly these findings."""

    message: ClassVar[str] = ACKNOWLEDGE_TEXT
    recovery: Recovery
    findings: tuple[Finding, ...]
    forget_commands: tuple[tuple[str, ...], ...]
