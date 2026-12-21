"""Checking that what was stated about the cache can actually be carried out.

The intent shown to the operator is the intent acted on, so a rental cannot say
one thing and do another. That mattering is not hypothetical: as first built,
what was described and what was done were two separate inputs, and a rental
could promise to reuse an existing volume while creating a second one that went
on costing storage nobody agreed to.

Anything an intent needs is therefore checked before the operator is asked, and
anything it does not need is refused rather than ignored --- a means supplied
for an intent that has no use for it is a caller believing something other than
what the operator is about to be shown. Nothing here creates or attaches
anything: what an intent needs to create a volume is the exact accepted terms
for it, and those are only ever acted on after the operator has agreed.
"""

from typing import TYPE_CHECKING

from compute_ops.core.guest_path import is_canonical_path
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan, creates_volume

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote


class VolumeMeansError(Exception):
    """Raised when what a rental states about the cache cannot be carried out."""

    def __init__(self, intent: VolumeIntent, reason: str) -> None:
        """Record which intent could not be honoured, and what was wrong."""
        self.intent = intent
        message = (
            f"a rental stating '{intent}' {reason}. Nothing has been rented: "
            f"what the operator is shown and what actually happens come from "
            f"the same decision, so this cannot be carried out as described"
        )
        super().__init__(message)


def require_canonical_mount(plan: VolumePlan, mount_path: str | None) -> None:
    """Refuse an alias spelling of the mount target before any provider access.

    The path is judged as spelled, never normalised. A plan that attaches nothing
    is left to the ordinary refusal of a stray mount path.
    """
    if plan.intent is VolumeIntent.DO_NOT_CREATE_VOLUME or mount_path is None:
        return
    if not is_canonical_path(mount_path):
        reason = "was given a mount path that is not one canonical absolute path"
        raise VolumeMeansError(plan.intent, reason)


def require_means(
    plan: VolumePlan,
    mount_path: str | None,
    volume: Quote | None,
) -> None:
    """Confirm a rental can do what it is about to say, before anyone agrees.

    Checked ahead of the confirmation deliberately: an operator asked to agree
    to a rental that then fails for want of a mount path has been asked to
    decide something already settled against them.
    """
    if plan.intent is VolumeIntent.DO_NOT_CREATE_VOLUME:
        require_nothing(plan, mount_path, volume)
        return
    if mount_path is None:
        raise VolumeMeansError(plan.intent, "was given nowhere to mount a volume")
    require_source(plan, volume)


def require_nothing(
    plan: VolumePlan,
    mount_path: str | None,
    volume: Quote | None,
) -> None:
    """Refuse the means of attaching a volume to a rental that attaches none."""
    if mount_path is not None or volume is not None:
        raise VolumeMeansError(
            plan.intent,
            "was given the means of attaching one anyway",
        )


def require_source(plan: VolumePlan, volume: Quote | None) -> None:
    """Confirm the volume an intent attaches can actually be got hold of."""
    if creates_volume(plan.intent):
        if volume is None:
            raise VolumeMeansError(plan.intent, "was given no way to create one")
        return
    if plan.existing_volume_id is None:
        raise VolumeMeansError(plan.intent, "names no volume to reuse")
    if volume is not None:
        raise VolumeMeansError(plan.intent, "was given a way to create one as well")
