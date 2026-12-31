#!/usr/bin/env python3
# Decide whether a failed-rental cleanup may begin, and keep its operation lock.
"""An unknown instance keeps its linked fresh volume unless cleanup was earned."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_lookup as look
from compute_ops.core import rental_cleanup_send as out
from compute_ops.core.candidate_evidence import detail
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError
from compute_ops.core.volume_shared import spare
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.cleanup_state import Cleanup


def covers(run: RentalRun, work: Cleanup, original: Unresolved | None) -> bool:
    """Say whether ``original`` is this run's own complete-negative wait.

    Anything but a complete negative authorizes nothing. A complete negative
    for another attempt is refused before any provider request is made.
    """
    if original is None or not isinstance(original.observation, CompleteNegative):
        return False
    origin = look.unidentified(work)
    ids = (original.attempt_id, run.attempt.attempt_id)
    if origin is None or ids != (origin.attempt_id, origin.attempt_id):
        message = "The original wait does not cover this unresolved instance"
        raise StateError(message)
    return True


def recover(run: RentalRun, op_id: str) -> None:
    """Settle readiness or failure through the guarded recovery step."""
    at = run.clock()
    with run.step(at) as db:
        recover_rental(db, run.proof, op_id, at)


def _kept(work: Cleanup, *, covered: bool) -> Target | None:
    """Return the fresh volume to leave alone while its instance is unknown."""
    volume = work.volume
    if look.unidentified(work) is None or covered or work.policy == "required":
        return None
    if volume is None or volume.identity is None or volume.gone or volume.exhausted:
        return None
    return Target(volume.identity, ResourceKind.VOLUME)


def begin(
    c: look.Cleaner, work: Cleanup, found: look.Findings, *, covered: bool
) -> bool:
    """Begin cleanup; False when the volume was kept for lack of a covering wait.

    Cleanup earned elsewhere is only resumed: a later run looks the label up
    once, and begins the volume only after an exact match is recovered.
    """
    kept, origin = _kept(work, covered=covered), look.unidentified(work)
    if kept is not None and origin is not None and not look.watch(c, origin, found):
        named = detail(found.seen, c.run.proof.provider)
        why = f"was kept; cleanup was not begun{named}"
        out.halt(found, kept, Status.UNKNOWN, why)
        return False
    recover(c.run, work.op_id)
    spare(c, look.read_work(c.run), found)  # before any delete of this pass
    return True


def hold(c: look.Cleaner, op_id: str) -> bool:
    """Keep the operation lock, or take it again only through its resumption."""
    activity = c.run.owner.activity
    if activity.current is None:
        try:
            resume(c.run.owner, look.decide(c.run), op_id)
        except StateError:
            return False
    return activity.current == op_id
