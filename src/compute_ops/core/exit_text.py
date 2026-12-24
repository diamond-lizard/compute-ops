#!/usr/bin/env python3
# Imported by rental checks and reports: the rate and the ways out of one instance.
"""A rate that was not established is never shown as zero."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.obstacle_types import Why
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.core.state.obstacle_types import Obstacle
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_rates import ObservedRate


def _refused(tool: ToolIdentity, obstacle: Obstacle) -> str:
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


def current_rate(rate: ObservedRate) -> str:
    """Word the listed rate, or say that it is unknown."""
    if isinstance(rate, PublishedRate):
        return f"current rate {rate.amount} {rate.currency}/{rate.unit}"
    return "current rate unknown"


def destroy_text(tool: ToolIdentity, target: str) -> str:
    """Offer the destroy command; it asks for its own confirmation."""
    return f"Destroy it with '{tool.command_name} destroy-instance {target}'"


def exits(tool: ToolIdentity, target: str, obstacle: Obstacle | None) -> str:
    """Offer destroying, and keeping only where adoption would accept it."""
    keep = f"'{tool.command_name} adopt --instance {target}'"
    if obstacle is None:
        return f"{destroy_text(tool, target)}, or keep it with {keep}."
    why = _refused(tool, obstacle)
    return f"{destroy_text(tool, target)}. It cannot be kept with {keep} while {why}."


def unseen_exits(tool: ToolIdentity, instance: ResourceId) -> str:
    """Offer the two commands which can end an unseen instance's pending state."""
    target = qualified(instance)
    return (
        f"{destroy_text(tool, target)}, or, once the console is checked, discard its "
        f"record with '{tool.command_name} forget --instance {target}', which does "
        "not prove that it is gone."
    )


def describe_unrecorded(
    ref: ResourceId,
    label: str,
    current: ObservedRate,
    tool: ToolIdentity,
    obstacle: Obstacle | None,
) -> str:
    """Name a tool instance without a record, what it may cost and the ways out."""
    target = qualified(ref)
    return (
        f"Instance {target} (label {label}) carries this tool's label but this "
        "state has no current record of it. It may be billing: "
        f"{current_rate(current)}. "
        "It may belong to another state directory that uses this account. This "
        f"instance is not deleted automatically. {exits(tool, target, obstacle)}"
    )
