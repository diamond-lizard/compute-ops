"""The one line that says whether a reconciliation needs attention.

Rendered from the same dictionary structured output carries, so the
summary can never name a category the rest of the report does not show.
"""

from vast_engine.reconcile_types import ReconciliationPayload


def summary_line(payload: ReconciliationPayload) -> str:
    """Return the line naming every disagreement, or their common absence."""
    counted = [
        _counted(len(payload["vanished"]), "vanished record", "vanished records"),
        _counted(
            len(payload["unattributable"]),
            "unattributable resource",
            "unattributable resources",
        ),
    ]
    found = [part for part in counted if part]
    if not found:
        return f"reconcile — account and records agree{_live_suffix(payload)}"
    return f"reconcile — {', '.join(found)}{_live_suffix(payload)}"


def _live_suffix(payload: ReconciliationPayload) -> str:
    """Return how to mention the live resources in a summary line."""
    if not payload["live"]:
        return "; nothing is live" if _problems(payload) == 0 else ""
    count = len(payload["live"])
    noun = "resource" if count == 1 else "resources"
    return f"; {count} live {noun}"


def _problems(payload: ReconciliationPayload) -> int:
    """Count every disagreement the summary names."""
    return len(payload["vanished"]) + len(payload["unattributable"])


def _counted(count: int, singular: str, plural: str) -> str:
    """Return a phrase naming so many things, empty when there are none."""
    return "" if count == 0 else f"{count} {singular if count == 1 else plural}"
