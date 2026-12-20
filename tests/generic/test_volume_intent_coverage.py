"""A guard that no volume intent can be added and then left unwired.

An intent nobody handled is still a perfectly valid value, so a case added
later and forgotten would not fail anywhere: the sentence would fall through to
whatever the last branch says, and the rental would attach whatever the last
condition happened to allow. Both are silent.

So every member is walked here, against a table that must name each one. Adding
a member without a row fails at once; adding a row that does not describe what
really happens fails as soon as it is rented under.
"""

from typing import TYPE_CHECKING, Any

from fake_agreement import carry_out

from compute_ops.core.volume_plan import (
    VolumeIntent,
    VolumePlan,
    creates_volume,
    describe_plan,
)

if TYPE_CHECKING:
    from pathlib import Path

# Every intent, and whether renting under it ends with a volume attached.
ATTACHES: dict[VolumeIntent, bool] = {
    VolumeIntent.REUSE: True,
    VolumeIntent.FRESH_ELSEWHERE: True,
    VolumeIntent.FRESH_BY_REQUEST: True,
    VolumeIntent.CREATE_VOLUME: True,
    VolumeIntent.DO_NOT_CREATE_VOLUME: False,
}


def means_for(intent: VolumeIntent) -> dict[str, Any]:
    """Return what one intent needs supplied alongside it, and nothing more."""
    if intent is VolumeIntent.DO_NOT_CREATE_VOLUME:
        return {}
    if creates_volume(intent):
        return {"mount_path": "/volume", "can_make": True}
    return {"mount_path": "/volume"}


def plan_under(intent: VolumeIntent) -> VolumePlan:
    """Return a plan carrying one intent, with a volume for it to name."""
    return VolumePlan(intent, existing_volume_id=9, existing_machine_id=20)


def test_the_table_here_covers_every_intent_there_is() -> None:
    assert set(ATTACHES) == set(VolumeIntent)


def test_every_intent_is_described_to_the_operator_in_its_own_words() -> None:
    described = {describe_plan(plan_under(intent)) for intent in VolumeIntent}
    assert len(described) == len(VolumeIntent)
    assert all(sentence.startswith("Volume:") for sentence in described)
    assert all("None" not in sentence for sentence in described)


def test_every_intent_can_be_rented_under_and_does_what_the_table_says(
    tmp_path: Path,
) -> None:
    for intent, attaches in ATTACHES.items():
        rental = carry_out(plan_under(intent), tmp_path, **means_for(intent))
        assert "Volume:" in rental.shown
        assert (rental.attached is not None) is attaches
