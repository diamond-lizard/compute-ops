#!/usr/bin/env python3
# Imported by rental checks and reports: word one returned instance and its ways out.
"""One wording everywhere; a rate that was not established is never shown as zero."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from compute_ops.core.exit_text import current_rate, destroy_text, exits
from compute_ops.core.instance_names import qualified
from compute_ops.core.labels import is_tool_label
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.obstacle_types import Why
from compute_ops.core.state.returned_history import Past

if TYPE_CHECKING:
    from compute_ops.core.state.obstacle_types import Obstacle
    from compute_ops.core.state.returned_value import Returned
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.provider_rates import ObservedRate

_HISTORY: Final = {
    Past.GONE: "this state recorded it as gone",
    Past.DELETED: "this state recorded it as deleted",
    Past.FORGOTTEN: "this state recorded it as forgotten",
    Past.REMOVED: "this state removed its record, as deleted or forgotten",
    Past.RELEASED: "this state released the rental attempt with its label",
}
_CANDIDATE: Final = (
    "this ID was only the unproven candidate of a rental attempt which this state "
    "released"
)


def _history(item: Returned) -> str:
    """Say what was recorded, about which instance, when and where."""
    text = _CANDIDATE if item.candidate else _HISTORY[item.past]
    if item.past_id not in (None, item.instance.native_id):
        text = (
            f"its label belongs to instance {item.instance.provider}:{item.past_id}, "
            f"and {text.replace(' it ', ' that one ').replace(' its ', ' that ')}"
        )
    if item.at is not None:
        text += f" at {datetime.fromtimestamp(item.at, UTC).isoformat()}"
    if item.attempt_id is not None:
        kept = "archived " if item.archived else ""
        text += f" ({kept}attempt {item.attempt_id})"
    return text


def _charges(item: Returned, current: ObservedRate) -> str:
    rate = item.accepted
    accepted = rate or "unknown"
    if isinstance(rate, Rate):
        accepted = f"{rate.amount} {rate.currency}/{rate.unit}"
    return f"{current_rate(current)}, accepted rate {accepted}"


def ways_out(
    item: Returned, tool: ToolIdentity, obstacle: Obstacle | None = None
) -> str:
    """Give the exact commands which destroy the instance or deliberately keep it.

    Only a complete tool label of this identity can be kept as it is, and keeping
    is not offered as a next step while adoption would refuse it.
    """
    target, prefix = qualified(item.instance), tool.label_prefix
    complete = item.label is not None and is_tool_label(prefix, item.label)
    if obstacle is not None or complete:
        return exits(tool, target, obstacle)
    wanted = item.expected
    known = wanted is not None and is_tool_label(prefix, wanted)
    named = f" {wanted}" if known else ""
    keep = (
        f"restore its tool label{named} in the provider's console and then run "
        f"'{tool.command_name} adopt --instance {target}' "
        "(without that label it cannot be kept)"
    )
    return f"{destroy_text(tool, target)}, or {keep}."


def describe_returned(
    item: Returned,
    current: ObservedRate,
    tool: ToolIdentity,
    obstacle: Obstacle | None = None,
) -> str:
    """Name the instance, its history, what it may cost and the two ways out."""
    label = "no label" if item.label is None else f"label {item.label}"
    listed = f"listed again, although {_history(item)}"
    if obstacle is not None and obstacle.why is Why.DAMAGED:
        listed = "listed"  # what state recorded cannot be told from damaged records
    return (
        f"Instance {qualified(item.instance)} ({label}) is {listed}. "
        f"It may be billing: {_charges(item, current)}. This "
        f"instance is not deleted automatically. {ways_out(item, tool, obstacle)}"
    )
