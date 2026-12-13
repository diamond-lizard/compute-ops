"""Deciding what happens to a workflow's cache when a particular offer is rented.

A volume cannot move: it belongs to the machine it was created on, and can only
ever be attached to an instance on that same machine. That constraint is not
turned into a decision about what to rent. The operator names the offer they
want, and this only works out what naming it implies for their cache --- which
is then stated before the rental is confirmed, so a second volume is never a
surprise.

Nothing here deletes anything. An old volume left behind by renting elsewhere,
or by asking for a fresh one, is kept, goes on costing storage, and stays
visible to the reconciliation check until the operator removes it deliberately.
"""

from collections.abc import Sequence

from vast_engine.state_records import VolumeRecord
from vast_engine.volume_plan import VolumeIntent, VolumePlan


def plan_for(
    existing: VolumeRecord | None,
    machine_id: int,
    *,
    fresh_requested: bool,
) -> VolumePlan:
    """Return what renting on one machine means for the workflow's cache.

    A workflow with no volume yet is having its first one made, which is a
    request for a cache rather than the absence of one; a rental deliberately
    without any cache is not asked for here, since this answers what renting
    means for a cache the caller wants kept.
    """
    if existing is None:
        return VolumePlan(VolumeIntent.CREATE_VOLUME)
    return VolumePlan(
        intent_for(existing, machine_id, fresh=fresh_requested),
        existing_volume_id=existing.vast_id,
        existing_machine_id=existing.machine_id,
    )


def without_volume() -> VolumePlan:
    """Return the plan for a rental deliberately involving no volume at all.

    Its own function rather than a flag on plan_for, because nothing about an
    existing volume or the machine being rented on bears on it: whatever the
    workflow has, this rental attaches none of it.
    """
    return VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME)


def intent_for(
    existing: VolumeRecord,
    machine_id: int,
    *,
    fresh: bool,
) -> VolumeIntent:
    """Return which of the three things will happen to an existing volume.

    Asking for a fresh one wins over reuse even on the volume's own machine:
    starting from a clean cache is sometimes exactly the point.
    """
    if fresh:
        return VolumeIntent.FRESH_BY_REQUEST
    if existing.machine_id == machine_id:
        return VolumeIntent.REUSE
    return VolumeIntent.FRESH_ELSEWHERE


def volume_on_machine(
    volumes: Sequence[VolumeRecord],
    machine_id: int,
) -> VolumeRecord | None:
    """Return this workflow's volume on one machine, if it has one there."""
    return next(
        (volume for volume in volumes if volume.machine_id == machine_id),
        None,
    )
