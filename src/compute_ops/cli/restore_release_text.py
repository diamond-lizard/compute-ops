#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_recovery_text beside an unresolved creation.
"""A recovery blocker of this kind names the command which releases the attempt."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.release_line import release_line
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from compute_ops.maintenance import Finding


def release_lines(found: Finding) -> list[str]:
    """Name the releasing command, if the finding is an unresolved creation."""
    kind, attempt = found.kind, found.attempt_id
    if found.code is not Code.UNRESOLVED_CREATION or kind is None or attempt is None:
        return []
    command = DEFAULT_TOOL_IDENTITY.command_name
    return [f"  {release_line(attempt, kind, command)}"]
