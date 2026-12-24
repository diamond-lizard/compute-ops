#!/usr/bin/env python3
# Imported by rental checks and reports: word one returned instance and its ways out.
"""One wording everywhere; a rate that was not established is never shown as zero."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.labels import parse_label
from compute_ops.core.state.returned_history import Past
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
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


def _history(item: Returned) -> str:
    """Say what was recorded, about which instance, when and where."""
    text = _HISTORY[item.past]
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
    now, accepted = "unknown", "unknown"
    if isinstance(current, PublishedRate):
        now = f"{current.amount} {current.currency}/{current.unit}"
    if (rate := item.accepted) is not None:
        accepted = f"{rate.amount} {rate.currency}/{rate.unit}"
    return f"current rate {now}, accepted rate {accepted}"


def ways_out(item: Returned, tool: ToolIdentity) -> str:
    """Give the exact commands which destroy the instance or deliberately keep it.

    Only a complete tool label of this identity can be kept as it is.
    """
    command, target = tool.command_name, qualified(item.instance)
    keep = f"'{command} adopt --instance {target}'"
    prefix = tool.label_prefix
    if item.label is None or parse_label(prefix, item.label) is None:
        wanted = item.expected
        known = wanted is not None and parse_label(prefix, wanted) is not None
        named = f" {wanted}" if known else ""
        keep = (
            f"restore its tool label{named} in the provider's console and then run "
            f"{keep} (without that label it cannot be kept)"
        )
    else:
        keep = f"keep it with {keep}"
    return f"Destroy it with '{command} destroy-instance {target}', or {keep}."


def describe_returned(item: Returned, current: ObservedRate, tool: ToolIdentity) -> str:
    """Name the instance, its history, what it may cost and the two ways out."""
    label = "no label" if item.label is None else f"label {item.label}"
    return (
        f"Instance {qualified(item.instance)} ({label}) is listed again, although "
        f"{_history(item)}. It may be billing: {_charges(item, current)}. This "
        f"instance is not deleted automatically. {ways_out(item, tool)}"
    )
