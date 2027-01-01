#!/usr/bin/env python3
# Judge a rental's saved pin and live endpoint inside the volume mount stage.
"""Both pin checks of the mount stage share its one deadline."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.checked_evidence import current_installation
from compute_ops.core.checked_pin import confirm_unchanged, verified_pin
from compute_ops.core.instance_names import qualified
from compute_ops.core.readiness_deadlines import timely
from compute_ops.core.readiness_terms import AttachmentNotVerifiedError
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.ssh_errors import InstanceNeverReadyError, SshError
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.checked_evidence import PinEvidence
    from compute_ops.core.readiness_deadlines import Deadline
    from compute_ops.core.readiness_terms import MountTarget
    from compute_ops.core.usable_known_hosts import PinLookup
    from compute_ops.providers.base.ssh_target import SshTarget

type Judged = tuple[SshTarget, PinEvidence]


class EndpointNotReconfirmedError(Exception):
    """The mount stage ran out of time after the attachment was verified."""

    def __init__(self, target: MountTarget) -> None:
        """Name the verified attachment and the stage's bound."""
        super().__init__(
            f"{qualified(target.volume)} at {target.mount_path} was verified, "
            f"but the endpoint of {qualified(target.instance)} could not be "
            f"confirmed again within {target.seconds}s"
        )


MOUNT_TIMEOUTS: Final = (AttachmentNotVerifiedError, EndpointNotReconfirmedError)


def timeout_cause(error: Exception) -> str:
    """Say that the mount stage timed out, and what an SSH wait last saw."""
    text = f"; volume mount stage timed out: {line_safe(error)}"
    found = error.__cause__
    return text + found.cause if isinstance(found, SshError) else text


def _timed_out(target: MountTarget, before: Judged | None) -> Exception:
    """Say which of the two checks ran out of time."""
    if before is None:
        return AttachmentNotVerifiedError(target)
    return EndpointNotReconfirmedError(target)


def judge_pin(
    resolve: Callable[[float], SshTarget],
    lookup: PinLookup,
    deadline: Deadline,
    target: MountTarget,
    before: Judged | None = None,
) -> Judged:
    """Resolve the endpoint now and judge the saved pin, only inside the deadline.

    The live target must be the promised instance. With no ``before`` the pin is
    proven against it; with it, target, key and installation must still be exactly
    what was proven. Any refusal propagates, and a late judgement is never used.
    """

    def judge(left: float) -> Judged:
        now = resolve(left)
        if now.instance != target.instance or (before and now != before[0]):
            message = "The resolved instance or endpoint is not the one verified"
            raise UnverifiedPinError(message)
        if before is None:
            return now, verified_pin(lookup, now, current_installation(lookup.root))
        confirm_unchanged(lookup, now, before[1])
        return before

    try:
        judged = timely(deadline, judge)
    except InstanceNeverReadyError as error:  # an endpoint wait spent the stage
        raise _timed_out(target, before) from error
    if judged is None:
        raise _timed_out(target, before)
    return judged
