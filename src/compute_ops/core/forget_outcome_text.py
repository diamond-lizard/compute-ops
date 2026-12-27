#!/usr/bin/env python3
# Imported by forced forgetting and its command: what goes besides the records.
"""Words only; nothing here reads or writes state."""

from typing import TYPE_CHECKING

from compute_ops.core.forget_report import HOST_KEY, INTERRUPTED

if TYPE_CHECKING:
    from compute_ops.core.state.forced_effects import Effects

_SENT = "a delete already sent may still take effect"


def only_leftovers(lines: list[str], qualified: str) -> bool:
    """Say whether forgetting only finished removals which name other IDs."""
    mine = f"{HOST_KEY}{qualified} "
    return all(
        line.startswith(HOST_KEY)
        and line.endswith(INTERRUPTED)
        and not line.startswith(mine)
        for line in lines
    )


def _closed(provider: str, going: Effects) -> list[str]:
    named = [f"instance {provider}:{native}" for _, _, native in going.markers]
    return named + [f"volume {provider}:{native}" for native in going.volumes]


def ending(provider: str, going: Effects) -> list[str]:
    """Say what forcing would close and end besides removing records."""
    lines = [
        f"closes the open deletion of {what}; {_SENT}"
        for what in _closed(provider, going)
    ]
    if going.ends:
        lines.append("ends the automatic cleanup of its rental")
    return lines


def ended(provider: str, going: Effects) -> list[str]:
    """Say what forcing closed and ended besides removing records."""
    lines = [
        f"open deletion of {what}, now closed; {_SENT}"
        for what in _closed(provider, going)
    ]
    if going.ends:
        lines.append("automatic cleanup of its rental, now ended")
    return lines
