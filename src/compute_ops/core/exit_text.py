#!/usr/bin/env python3
# Imported by rental checks and reports: the rate and the ways out of one instance.
"""A rate that was not established is never shown as zero."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.misfit_text import unfit
from compute_ops.core.obstacle_text import refused
from compute_ops.core.state.obstacle_types import Why
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.core.state.obstacle_types import Obstacle
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_rates import ObservedRate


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
    if obstacle is not None and obstacle.why is Why.DAMAGED:
        return unfit(tool.command_name, target)
    keep = f"'{tool.command_name} adopt --instance {target}'"
    if obstacle is None:
        return f"{destroy_text(tool, target)}, or keep it with {keep}."
    why = refused(tool, obstacle)
    return f"{destroy_text(tool, target)}. It cannot be kept with {keep} while {why}."


def unseen_exits(tool: ToolIdentity, instance: ResourceId, *, misfit: bool) -> str:
    """Offer the two commands which can end an unseen instance's pending state."""
    target = qualified(instance)
    if misfit:
        return unfit(tool.command_name, target)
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
    found = (
        " but this state has no current record of it",
        "It may belong to another state directory that uses this account. ",
    )
    if obstacle is not None and obstacle.why is Why.DAMAGED:
        found = ("", "")
    return (
        f"Instance {target} (label {label}) carries this tool's label{found[0]}. "
        f"It may be billing: {current_rate(current)}. {found[1]}"
        f"This instance is not deleted automatically. {exits(tool, target, obstacle)}"
    )
