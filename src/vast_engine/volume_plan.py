"""What renting a named offer will do to the workflow's persistent volume.

Whichever of these is about to happen is stated before the rental is confirmed,
along with the fact that an existing volume is kept rather than removed --- so a
second volume, and the storage it goes on costing, is always something the
operator agreed to rather than something they discover later.

The intent is also what decides the matter, not merely how it is described. The
sentence shown to the operator and the volume the instance actually comes up
with are derived from this one value, so a confirmation promising a cache that
is never attached, or quietly creating a second volume beside the one it named,
is not something that can be expressed.
"""

from dataclasses import dataclass
from enum import StrEnum


class VolumeIntent(StrEnum):
    """What will become of the workflow's cache when this offer is rented.

    Three of these create a volume, and they are kept apart because the reason
    differs and the operator is told which one applies: a workflow's first cache
    is not the same event as one made because the offer is on another machine
    and a volume cannot follow, nor as one asked for outright to start clean.
    ``CREATE_VOLUME`` is therefore read as "this workflow's first one" rather
    than as the only case that creates anything.

    ``DO_NOT_CREATE_VOLUME`` is the one intent under which no volume is attached
    at all. It is not "none yet": it is a rental deliberately without a cache,
    for an instance too short-lived for one to earn its cost, and it is never
    what a workflow keeping a cache asks for.
    """

    REUSE = "reuse"
    FRESH_ELSEWHERE = "fresh elsewhere"
    FRESH_BY_REQUEST = "fresh by request"
    CREATE_VOLUME = "create volume"
    DO_NOT_CREATE_VOLUME = "do not create volume"


CREATING_INTENTS = frozenset(
    {
        VolumeIntent.CREATE_VOLUME,
        VolumeIntent.FRESH_ELSEWHERE,
        VolumeIntent.FRESH_BY_REQUEST,
    },
)


@dataclass(frozen=True)
class VolumePlan:
    """The intent, and what an operator needs to know about it."""

    intent: VolumeIntent
    existing_volume_id: int | None = None
    existing_machine_id: int | None = None


def creates_volume(intent: VolumeIntent) -> bool:
    """Return whether this intent brings a new volume into existence."""
    return intent in CREATING_INTENTS


def describe_plan(plan: VolumePlan) -> str:
    """Return the sentence about the cache shown before a rental is confirmed."""
    if plan.intent is VolumeIntent.REUSE:
        return (
            f"Cache: your existing volume {plan.existing_volume_id} is on this "
            f"machine and will be attached and reused."
        )
    if plan.intent is VolumeIntent.CREATE_VOLUME:
        return "Cache: a new volume will be created for this workflow."
    if plan.intent is VolumeIntent.DO_NOT_CREATE_VOLUME:
        return (
            "Cache: none. No volume will be attached, so nothing survives this "
            "instance and a later run installs and downloads everything again."
        )
    return f"Cache: {kept_note(plan)}"


def kept_note(plan: VolumePlan) -> str:
    """Return why a fresh volume is being made, and what happens to the old one."""
    reason = (
        "this offer is on a different machine, and a volume cannot follow"
        if plan.intent is VolumeIntent.FRESH_ELSEWHERE
        else "you asked for a fresh one"
    )
    return (
        f"a new volume will be created because {reason}. Your existing volume "
        f"{plan.existing_volume_id} on machine {plan.existing_machine_id} is "
        f"kept, and goes on costing storage until you delete it deliberately."
    )
