#!/usr/bin/env python3
# Imported by forgetting: put its question, stricter for an unseen instance.
"""Only an interactive answer forgets an instance the provider never showed."""

from typing import TYPE_CHECKING

from compute_ops.core.forget_text import describe, describe_unseen, kept_volume
from compute_ops.core.recovery_permissions import ask, require_answer

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.forget_recorded import Shown


def agreed(
    shown: Shown,
    target: Target,
    command: str,
    confirmation: Confirmation,
    *,
    recovering: bool,
) -> bool:
    """Show what forgetting means and return whether the operator agreed."""
    action = f"forget what is recorded about {target.kind.value} {target.qualified}"
    if shown.unseen is None:
        summary = describe(target.qualified, shown.lines, shown.warning)
    else:
        require_answer(confirmation, recovering=recovering)
        summary = describe_unseen(shown.unseen, shown.lines, command, shown.warning)
    try:
        return ask(action, summary, confirmation, recovering=recovering)
    except EOFError:
        return False


def kept(shown: Shown, command: str) -> list[str]:
    """Return the line about the volume a forgotten unseen instance leaves."""
    item = shown.unseen
    if item is None:
        return []
    fresh = item.fresh_volume is not None
    volume = kept_volume(item.volume, fresh=fresh, command=command)
    return [] if volume is None else [volume]
