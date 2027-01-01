#!/usr/bin/env python3
# Word what a rent did, found and left behind; no endpoint or credential appears.
"""Reports come from typed evidence only and grant no authority to anything."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified

if TYPE_CHECKING:
    from compute_ops.core.destroy_resume_results import Result
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_recovery_report import Recovery
    from compute_ops.core.tool_identity import ToolIdentity


@dataclass(frozen=True, slots=True)
class Prior:
    """Earlier work this invocation did under the writer before any consent.

    ``tool`` names the program in advice about what that work left.
    """

    deletions: tuple[Result, ...]
    recovery: Recovery
    tool: ToolIdentity


def cleanup_lines(cleanup: CleanupResult) -> list[str]:
    """Describe what cleanup settled, adopted and what may still exist."""
    lines = [f"Settled: {r.detail}" for r in cleanup.results if r.settled]
    survivors = [r.detail for r in cleanup.results if not r.settled]
    lines += [r.detail for r in cleanup.resources] or survivors
    lines += [
        f"Recorded {a.kind.value} {qualified(a.identity)}" for a in cleanup.adopted
    ]
    late = cleanup.late
    lines += [f"Late match, not adopted: {qualified(late.identity)}"] if late else []
    return lines


def blockers(prior: Prior) -> list[str]:
    """Say why earlier work stops this invocation before anything is asked."""
    found, recovery = [], prior.recovery
    if recovery.restoring:
        found.append("A restoration recovery is pending; nothing was rented")
    if recovery.adopted:
        found.append("An earlier rental's resource was found and recorded; run again")
    if recovery.unresolved:
        found.append("An earlier creation is unresolved and may bill; resolve it first")
    return found


def failure_text(delivery: Delivery) -> str:
    """Word an unready delivery: its reason, what settled, what may still bill.

    What the blacklist did, or how to add the machine, follows the cleanup lines.
    """
    lines = [f"The rental did not become ready ({delivery.status.value})."]
    lines += [delivery.detail] if delivery.detail else []
    lines += [f"  {report.detail}" for report in delivery.resources]
    if delivery.cleanup is not None:
        lines += [f"  {line}" for line in cleanup_lines(delivery.cleanup)]
    lines += [delivery.blacklist_note] if delivery.blacklist_note else []
    lines.append("No further create will be sent automatically.")
    return "\n".join(dict.fromkeys(lines))
