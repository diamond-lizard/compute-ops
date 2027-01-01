#!/usr/bin/env python3
# Imported by readiness and cleanup: a fresh volume another instance uses is kept.
"""The record is made before anything else is deleted and is never withdrawn."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import (
    BILLING,
    Result,
    Status,
    destroy_command,
    what,
)
from compute_ops.core.instance_names import qualified
from compute_ops.core.lost_create_user import foreign, lost_label
from compute_ops.core.readiness_terms import AttachmentRejectedError
from compute_ops.core.state.cleanup_progress import advance_cleanup
from compute_ops.core.state.volume_kept import keep_volume
from compute_ops.core.volume_order_text import after_users
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core import rental_cleanup_lookup as look
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.providers.base.identity import ResourceId


class VolumeSharedError(AttachmentRejectedError):
    """The volume is also listed as used by an instance other than the rented one."""

    def __init__(self, volume: ResourceId, others: list[ResourceId]) -> None:
        """Name the volume and the other instances; both are left alone."""
        names = ", ".join(map(qualified, others))
        super().__init__(
            f"volume {qualified(volume)} is also listed as used by {names}; neither "
            "the volume, which keeps billing, nor that instance is touched"
        )


def shared_failure(error: object) -> bool:
    """Say whether another listed instance failed, also beneath a later error."""
    while isinstance(error, BaseException):
        if isinstance(error, VolumeSharedError):
            return True
        error = error.__context__
    return False


def record_kept(run: RentalRun, op_id: str) -> None:
    """Commit durably that automatic cleanup never deletes the fresh volume."""
    at = run.clock()
    with run.step(at) as db:
        keep_volume(db, op_id, at)
        advance_cleanup(db, op_id, at)  # finishes one with nothing else to delete


def spare(
    c: look.Cleaner,
    work: Cleanup,
    found: look.Findings,
    sending: ResourceKind | None = None,
) -> bool:
    """Leave the fresh volume alone while it lists an instance not the rental's.

    ``sending`` is the kind about to be deleted. Ahead of an instance delete, the
    lists are read once per cleanup, without retries. An absent or unreadable
    user list changes nothing. While the rental's instance ID is unknown, a
    single user listed with the label sent for it only holds the volume back;
    another or unreadable label, and two users, keep it. Return whether to read
    the state again.
    """
    volume, machine = work.volume, work.instance
    if volume is None or volume.identity is None or volume.gone or volume.exhausted:
        return False
    early = work.first is ResourceKind.INSTANCE
    if work.volume_policy in ("settled", "retired") or (early and found.looked):
        return False
    found.looked = found.looked or early
    own = None if machine is None else machine.identity
    label = lost_label(c.run, work)
    target = Target(volume.identity, ResourceKind.VOLUME)
    port = c.resolved.port
    users = set(port.users(target, once=early)) - {own}
    recorded = bool(users) if label is None else foreign(port, users, label)
    if not recorded and not (users and sending is ResourceKind.VOLUME):
        return False
    names = ", ".join(sorted(map(qualified, users)))
    text = (
        f"{what(target)} is kept: also listed as used by {names}; {BILLING}; "
        f"to delete: {destroy_command(target, c.run.tool.command_name)}"
        f"{after_users(machine)}"
    )
    found.stopped[ResourceKind.VOLUME] = Result(target, Status.BLOCKED, text)
    if recorded:
        record_kept(c.run, work.op_id)
    return recorded or sending is ResourceKind.VOLUME
