#!/usr/bin/env python3
# Describe what one failed-rental cleanup pass settled, adopted and left behind.
"""The report is evidence for the caller; it never grants consent to try again."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import BILLING, Result, Status, what
from compute_ops.core.state.cleanup_progress import delete_outcomes
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core import rental_cleanup_lookup as look
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.resources import Target as Found
    from compute_ops.providers.base.provider_observation import Inconclusive

SETTLED = {"deleted": Status.DELETED, "gone": Status.GONE}


@dataclass(frozen=True, slots=True)
class CleanupResult:
    """What one pass adopted and left; evidence, never consent to retry.

    ``final_negative`` is only for the original run, after its own complete
    negative and a last complete negative with nothing left, adopted or late.
    ``late`` is an exact match seen without the lock, so it is not committed.
    ``lock_held`` says the run still owns its operation lock on return.
    """

    ready: bool
    adopted: tuple[Found, ...]
    results: tuple[Result, ...]
    observation: CompleteNegative | Inconclusive | None
    late: Found | None
    final_negative: bool
    lock_held: bool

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
    kinds = ((ResourceKind.INSTANCE, work.instance), (ResourceKind.VOLUME, work.volume))
    reported: list[Result] = []
    for kind, origin in kinds:
        if origin is None or origin.identity is None:
            continue
        state, reply = outcomes.get(kind, ("", None))
        result = _describe(Target(origin.identity, kind), state, reply)
        if origin.gone and not state:
            result = _describe(result.target, "gone", None)
        reported.append(found.stopped.get(kind) or result)
    return reported


def summarize(
    c: look.Cleaner,
    work: Cleanup,
    found: look.Findings,
    *,
    ready: bool,
    covered: bool,
) -> CleanupResult:
    """Build the report; a final negative needs a clean, still-locked original."""
    held = c.run.owner.activity.current == work.op_id
    instance, volume = work.instance, work.volume
    left = bool(volume and not volume.gone)
    left = left or bool(instance and instance.identity and not instance.gone)
    clear = not (found.adopted or found.stopped or found.late or left)
    final = covered and held and clear and isinstance(found.seen, CompleteNegative)
    results = () if ready else tuple(_results(c, work, found))
    adopted = tuple(found.adopted)
    return CleanupResult(ready, adopted, results, found.seen, found.late, final, held)
