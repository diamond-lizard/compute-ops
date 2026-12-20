"""Plan volume attachment without choosing the instance offer.

A volume cannot move: it belongs to the machine it was created on, and can only
ever be attached to an instance on that same machine. That constraint is not
turned into a decision about what to rent. The operator names the offer they
want, and this only works out what naming it implies for their storage --- which
is then stated before the rental is confirmed, so a second volume is never a
surprise.

Nothing here deletes anything. An old volume left behind by renting elsewhere,
or by asking for a fresh one, is kept, goes on costing storage, and stays
visible to the reconciliation check until the operator removes it deliberately.
"""

from typing import TYPE_CHECKING

from compute_ops.core.volume_plan import VolumeIntent, VolumePlan

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.volume_view import ExistingVolume


def plan_for(
    existing: ExistingVolume | None,
    machine_id: int,
    *,
    fresh_requested: bool,
) -> VolumePlan:
    """Plan an attachment for the machine the caller selected.

    With no existing volume, create one. Use ``without_volume`` when the
    caller explicitly requests no attachment.
    """
    if existing is None:
        return VolumePlan(VolumeIntent.CREATE_VOLUME)
    return VolumePlan(
        intent_for(existing, machine_id, fresh=fresh_requested),
        existing_volume_id=existing.volume_id,
        existing_machine_id=existing.machine_id,
    )


def without_volume() -> VolumePlan:
    """Return the plan for a rental deliberately involving no volume at all.

    Its own function rather than a flag on plan_for, because nothing about an
    existing volume or the selected machine affects that decision.
    """
    return VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME)


def intent_for(
    existing: ExistingVolume,
    machine_id: int,
    *,
    fresh: bool,
) -> VolumeIntent:
    """Return which of the three things will happen to an existing volume.

    Asking for a fresh one wins over reuse even on the volume's own machine:
    starting with empty storage can be the point.
    """
    if fresh:
        return VolumeIntent.FRESH_BY_REQUEST
    if existing.machine_id == machine_id:
        return VolumeIntent.REUSE
    return VolumeIntent.FRESH_ELSEWHERE


def volume_on_machine(
    volumes: Sequence[ExistingVolume],
    machine_id: int,
) -> ExistingVolume | None:
    """Return the first supplied volume on the selected machine, if any."""
    return next(
        (volume for volume in volumes if volume.machine_id == machine_id),
        None,
    )
