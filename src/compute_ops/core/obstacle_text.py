#!/usr/bin/env python3
# Imported by the exit wording: what keeps an instance from being kept now.
"""Each reason names what clears it, using only commands which work on it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.obstacle_types import Why

if TYPE_CHECKING:
    from compute_ops.core.state.obstacle_types import Obstacle
    from compute_ops.core.tool_identity import ToolIdentity


def refused(tool: ToolIdentity, obstacle: Obstacle) -> str:
    """Say what is in the way of keeping it and what clears that."""
    why, subject = obstacle
    if why is Why.LISTED:
        return (
            f"listed instance {subject} carries the same label; that works once only "
            "one listed instance carries it"
        )
    if why is Why.RECORDED:
        return (
            f"this state still records instance {subject}, which is not listed, under "
            "that label; check the console, then remove that record with "
            f"'{tool.command_name} forget --instance {subject}' first"
        )
    if why is Why.RELABELLED:
        return (
            f"this state records instance {subject} under that label although it is "
            "now listed under another; that works once "
            f"'{tool.command_name} destroy-instance {subject}' has removed it"
        )
    if why is Why.ATTEMPT:
        return (
            f"unresolved rental attempt {subject} names it; settle that first with "
            f"'{tool.command_name} forget --rental-attempt {subject}'"
        )
    return "its deletion is pending; the destroy command finishes that"
