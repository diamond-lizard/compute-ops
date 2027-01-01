#!/usr/bin/env python3
# Imported by the previews and reports of an instance never shown.
"""Say what a delete or a close does to it and to its volume, from recorded facts."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.misfit_text import unfit
from compute_ops.core.state.damaged_price import hourly_text
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from compute_ops.core.state.unseen_instances import UnseenInstance


def _volume(item: UnseenInstance) -> str:
    if item.volume is None:
        return "linked volume: none"
    named = f"linked volume: volume {qualified(item.volume)}"
    if item.fresh_volume is None:
        return f"{named}, kept"
    return (
        f"{named}, made for it: this command keeps it and it bills until it is "
        "deleted; once the instance counts as deleted, a later rental may delete "
        "it automatically"
    )


def _recorded(item: UnseenInstance) -> str:
    rate = hourly_text(item.hourly_rate, item.currency)
    return f"Recorded: accepted {rate}; {_volume(item)}"


def sending(item: UnseenInstance, *, sighted: bool) -> str:
    """Describe an unlisted one whose delete agreeing sends."""
    after = "it stays pending afterwards"
    if sighted:
        after = (
            "if that is acknowledged and the complete list then does not have it, "
            "it is taken to be deleted, else it stays pending"
        )
    return (
        "the provider does not currently show this instance and has never shown "
        f"it, so it may exist and be billing. {_recorded(item)}. Agreeing sends "
        f"its delete; {after}"
    )


def closing_acknowledged(item: UnseenInstance) -> str:
    """Describe one whose acknowledged delete agreeing settles without a send."""
    return (
        "the provider acknowledged an earlier delete but has never shown this "
        "instance, and the complete list for this API key does not have it. It may "
        f"still exist and be billing. {_recorded(item)}. Agreeing takes it to be "
        "deleted, and nothing is sent."
    )


def pending(item: UnseenInstance, *, acknowledged: bool) -> str:
    """Say what was sent, what may still be billing and what can end that."""
    sent = "the deletion is not confirmed"
    if acknowledged:
        sent = "the delete was acknowledged"
    ways = (
        "until it is seen, deliberately forgotten, or, its delete acknowledged, "
        "missing from a complete list read with a key that sees every instance. "
        "Check the provider's console"
    )
    if item.misfit:  # Neither plain forgetting nor settling works on such a record.
        target = qualified(item.instance)
        advice = unfit(DEFAULT_TOOL_IDENTITY.command_name, target)
        ways = f"while its records are damaged. {advice}"
    return (
        f"{sent}, but the provider has never shown {item}, so it stays pending: it "
        f"may still exist and be billing, and no new rental is allowed {ways}"
    )
