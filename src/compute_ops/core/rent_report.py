#!/usr/bin/env python3
# Word what a rent did, found and left behind; no endpoint or credential appears.
"""Reports come from typed evidence only and grant no authority to anything."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.rental_repair_pin import PinRepair
from compute_ops.core.rental_resource_report import qualified
from compute_ops.core.rental_selection_summary import describe

if TYPE_CHECKING:
    from compute_ops.core.destroy_resume_results import Result
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_recovery_report import Handled, Recovery
    from compute_ops.core.rental_selection_types import PreparedRental

CLEANUP: Final = (
    "Cleanup: a failed rental may destroy its instance and new volume, never an "
    "existing one; what is not confirmed gone can still bill"
)


@dataclass(frozen=True, slots=True)
class Prior:
    """Earlier work this invocation did under the writer before any consent."""

    deletions: tuple[Result, ...]
    recovery: Recovery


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


def _handled(item: Handled) -> list[str]:
    lines = [f"  {s.kind} {s.label}: {s.outcome}{s.named}" for s in item.rechecks]
    lines += [f"  skipped: {item.skipped}"] if item.skipped else []
    if item.pin.outcome is not PinRepair.NONE:
        lines.append(f"  pin {item.pin.outcome.value}: {item.pin.detail}")
    lines += ["  readiness bookkeeping finished"] if item.completed else []
    lines += [f"  {r.detail}" for r in item.resources]
    lines += [f"  {x}" for x in cleanup_lines(item.cleanup)] if item.cleanup else []
    return [f"Earlier rental {item.op_id}:", *lines] if lines else []


def prior_lines(prior: Prior) -> list[str]:
    """Describe earlier deletions, rechecked rentals and late released labels."""
    lines = [f"Earlier deletion: {result.detail}" for result in prior.deletions]
    for item in prior.recovery.handled:
        lines += _handled(item)
    lines += [
        f"Released {late.kind.value} label {late.label} (attempt "
        f"{late.release.attempt_id}, {late.release.reason.value}) now exists as "
        f"{qualified(late.found)}; this run did not adopt it"
        for late in prior.recovery.late
    ]
    if n := prior.recovery.unchecked:
        lines.append(f"{n} released label(s) could not be read conclusively")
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


def preview_text(prepared: PreparedRental, prior: Prior, *notes: str) -> str:
    """Show the exact terms, cleanup warning, earlier work and other warnings."""
    lines = ["About to rent:", *(f"  {line}" for line in describe(prepared))]
    return "\n".join([*lines, f"  {CLEANUP}", *prior_lines(prior), *notes])


def failure_text(delivery: Delivery) -> str:
    """Word an unready delivery: its reason, what settled, what may still bill."""
    lines = [f"The rental did not become ready ({delivery.status.value})."]
    lines += [delivery.detail] if delivery.detail else []
    lines += [f"  {report.detail}" for report in delivery.resources]
    if delivery.cleanup is not None:
        lines += [f"  {line}" for line in cleanup_lines(delivery.cleanup)]
    lines.append("No further create will be sent automatically.")
    return "\n".join(dict.fromkeys(lines))
