# Check what each volume intent says and which volume a machine can reuse.
"""Pure planning: five intents keep five distinct meanings for the operator."""

import pytest

from compute_ops.core.volume_plan import VolumeIntent, VolumePlan, describe_plan
from compute_ops.core.volume_planning import volume_on_machine
from compute_ops.core.volume_view import ExistingVolume
from compute_ops.providers.base.identity import ResourceId

ON_TWENTY = ExistingVolume(ResourceId("vast", "9"), 20)
ELSEWHERE = ExistingVolume(ResourceId("vast", "8"), 11)
KEPT = ("existing volume 9 on machine 20", "is kept", "goes on costing storage")


def say(intent: VolumeIntent) -> str:
    return describe_plan(
        VolumePlan(intent, existing_volume_id=9, existing_machine_id=20)
    )


def test_reusing_says_the_existing_volume_is_attached_and_reused() -> None:
    text = say(VolumeIntent.REUSE)
    assert "existing volume 9" in text
    assert "will be attached and reused" in text


def test_a_first_volume_says_a_new_one_is_created_and_attached() -> None:
    assert "new volume will be created and attached" in say(VolumeIntent.CREATE_VOLUME)


def test_no_volume_says_none_is_attached() -> None:
    text = say(VolumeIntent.DO_NOT_CREATE_VOLUME)
    assert "none" in text.lower()
    assert "existing volume" not in text


@pytest.mark.parametrize(
    ("intent", "why"),
    [
        (VolumeIntent.FRESH_ELSEWHERE, "different machine"),
        (VolumeIntent.FRESH_BY_REQUEST, "you asked for a fresh one"),
    ],
)
def test_a_fresh_volume_names_why_and_keeps_the_old_one_with_its_cost(
    intent: VolumeIntent, why: str
) -> None:
    text = say(intent)
    assert "a new volume will be created" in text
    assert why in text
    assert all(part in text for part in KEPT)


def test_the_volume_on_a_machine_is_the_one_that_can_be_reused_there() -> None:
    volumes = [ELSEWHERE, ON_TWENTY]
    assert volume_on_machine(volumes, 20) == ON_TWENTY
    assert volume_on_machine(volumes, 99) is None
