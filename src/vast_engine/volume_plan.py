"""Describe the planned volume attachment for a named offer.

Whichever of these is about to happen is stated before the rental is confirmed,
along with the fact that an existing volume is kept rather than removed --- so a
second volume, and the storage it goes on costing, is always something the
operator agreed to rather than something they discover later.

The intent is also what decides the matter, not merely how it is described. The
sentence shown to the operator and the volume the instance actually comes up
with are derived from this one value, so a confirmation promising a volume that
is never attached, or quietly creating a second volume beside the one it named,
is not something that can be expressed.
"""

from dataclasses import dataclass
from enum import StrEnum


class VolumeIntent(StrEnum):
    """Whether to attach an existing volume, create a new one or attach none.

    The creation intents distinguish an initial volume from a replacement
    requested by the caller or required by placement. None deletes storage.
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
    """Return the sentence about the volume shown before a rental is confirmed."""
    if plan.intent is VolumeIntent.REUSE:
        return (
            f"Volume: your existing volume {plan.existing_volume_id} is on this "
            f"machine and will be attached and reused."
        )
    if plan.intent is VolumeIntent.CREATE_VOLUME:
        return "Volume: a new volume will be created and attached."
    if plan.intent is VolumeIntent.DO_NOT_CREATE_VOLUME:
        return "Volume: none. No persistent volume will be attached."
    return f"Volume: {kept_note(plan)}"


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
