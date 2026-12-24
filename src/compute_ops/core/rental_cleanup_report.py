#!/usr/bin/env python3
# Describe what one failed-rental cleanup pass settled, adopted and left behind.
"""The report is evidence for the caller; it never grants consent to try again."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import BILLING, Result, Status, what
from compute_ops.core.rental_cleanup_unseen import unseen_results
from compute_ops.core.rental_resource_report import ResourceReport, resources
from compute_ops.core.retry_quit_state import Ticket, issue
from compute_ops.core.state.cleanup_progress import delete_outcomes
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core import rental_cleanup_lookup as look
    from compute_ops.core.original_observation import Undecided
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.resources import Target as Found
    from compute_ops.providers.base.provider_observation import CompleteNegative

SETTLED = {"deleted": Status.DELETED, "gone": Status.GONE}


@dataclass(frozen=True, slots=True)
class CleanupResult:
    """What one pass adopted and left; evidence, never consent to retry.

    ``ticket`` is only the original run's own final complete negative, bound to it.
    ``late`` is an exact match seen without the lock, so it is not committed.
    ``lock_held`` says the run still owns its operation lock on return.
    """

    ready: bool
    adopted: tuple[Found, ...]
    results: tuple[Result, ...]
    observation: CompleteNegative | Undecided | None
    late: Found | None
    ticket: Ticket | None
    lock_held: bool
    resources: tuple[ResourceReport, ...] = ()

    @property
    def final_negative(self) -> bool:
        """Say whether the original run earned a retry-or-quit ticket."""
        return self.ticket is not None

    @property
    def surviving(self) -> tuple[Result, ...]:
        """Return the targets not proven gone."""
        return tuple(r for r in self.results if not r.settled)


def _describe(target: Target, state: str, reply: str | None) -> Result:
    """Name a target's ledger state, with the last reply when it was not deleted."""
    if state in SETTLED:
        return Result(target, SETTLED[state], f"{what(target)} is {state}")
    last = f"; last reply {reply}" if reply else ""
    if state == "exhausted":
        text = f"no tries remain for {what(target)}{last}; {BILLING}"
        return Result(target, Status.EXHAUSTED, text)
    text = f"{what(target)} is not confirmed gone{last}; {BILLING}"
    return Result(target, Status.UNKNOWN, text)


def _results(c: look.Cleaner, work: Cleanup, found: look.Findings) -> list[Result]:
    """Describe each identified target from the ledger, or why it was left."""
    with installation(c.run.owner.root) as tree, snapshot(tree) as db:
        outcomes = delete_outcomes(db, work.op_id)
        hidden = unseen_results(db, work, outcomes)
    kinds = ((ResourceKind.INSTANCE, work.instance), (ResourceKind.VOLUME, work.volume))
    reported: list[Result] = []
    for kind, origin in kinds:
        if origin is None or origin.identity is None:
            continue
        state, reply = outcomes.get(kind, ("", None))
        result = _describe(Target(origin.identity, kind), state, reply)
        if origin.gone and not state:
            result = _describe(result.target, "gone", None)
        reported.append(found.stopped.get(kind) or hidden.get(kind) or result)
    return reported


def summarize(
    c: look.Cleaner, work: Cleanup, found: look.Findings, *, ready: bool, covered: bool
) -> CleanupResult:
    """Build the report; a ticket needs a clean, still-locked original."""
    locked = c.run.owner.activity.current == work.op_id
    ticket = issue(c.run, work, found, covered=covered)
    results = () if ready else tuple(_results(c, work, found))
    kept = {r.target.kind: r for r in results}
    reports = () if ready else resources(work, kept)
    adopted = tuple(found.adopted)
    return CleanupResult(
        ready, adopted, results, found.seen, found.late, ticket, locked, reports
    )
