"""The one line that says whether a reconciliation needs attention.

Rendered from the same dictionary structured output carries, so the
summary can never name a category the rest of the report does not show.
Running work is mentioned but never counted as a disagreement.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.reconcile_types import ReconciliationPayload


def summary_line(payload: ReconciliationPayload) -> str:
    """Return the line naming every disagreement, or their common absence."""
    counted = [
        _counted(len(payload["vanished"]), "vanished record", "vanished records"),
        _counted(
            len(payload["unattributable"]),
            "unattributable resource",
            "unattributable resources",
        ),
        _counted(
            len(payload["unclear_attempts"]),
            "unclear creation attempt",
            "unclear creation attempts",
        ),
        _counted(
            len(payload["orphaned_host_keys"]),
            "orphaned host-key record",
            "orphaned host-key records",
        ),
        _counted(
            len(payload["interrupted"]),
            "interrupted operation",
            "interrupted operations",
        ),
    ]
    found = [part for part in counted if part]
    head = ", ".join(found) if found else "account and records agree"
    return f"reconcile — {head}{_live_suffix(payload, problems=bool(found))}"


def _live_suffix(payload: ReconciliationPayload, *, problems: bool) -> str:
    """Return how to mention the live and running resources in a summary line."""
    count = len(payload["live"])
    noun = "resource" if count == 1 else "resources"
    running = len(payload["active"])
    active = f"; {running} operation{'' if running == 1 else 's'} running"
    tail = active if running else ""
    if count:
        return f"; {count} live {noun}{tail}"
    return tail if problems else f"; nothing is live{tail}"


def _counted(count: int, singular: str, plural: str) -> str:
    """Return a phrase naming so many things, empty when there are none."""
    return "" if count == 0 else f"{count} {singular if count == 1 else plural}"
