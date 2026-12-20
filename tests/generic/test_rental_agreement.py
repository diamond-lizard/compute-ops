"""Tests that a rental does to the cache exactly what it told the operator.

Neither of the tests that existed could have caught the defect these are for:
one checked the sentence shown, the other the request sent, each for a plan
built separately by hand, so nothing ever asked whether the two agreed for one
and the same rental. Each test here builds a single rental and reads both.
"""

from typing import TYPE_CHECKING

from fake_agreement import carry_out
from fake_rental import MADE_VOLUME_ID

from compute_ops.core.volume_plan import VolumeIntent, VolumePlan

if TYPE_CHECKING:
    from pathlib import Path

REUSE = VolumePlan(VolumeIntent.REUSE, existing_volume_id=9, existing_machine_id=20)
ELSEWHERE = VolumePlan(
    VolumeIntent.FRESH_ELSEWHERE,
    existing_volume_id=9,
    existing_machine_id=11,
)
BY_REQUEST = VolumePlan(
    VolumeIntent.FRESH_BY_REQUEST,
    existing_volume_id=9,
    existing_machine_id=20,
)
FIRST = VolumePlan(VolumeIntent.CREATE_VOLUME)


def test_saying_a_volume_is_reused_means_that_volume_and_no_other(
    tmp_path: Path,
) -> None:
    rental = carry_out(REUSE, tmp_path, mount_path="/volume")
    assert "volume 9 is on this machine and will be attached" in rental.shown
    assert rental.attached == 9
    assert rental.made == []


def test_saying_a_first_volume_is_created_means_one_is_made_and_attached(
    tmp_path: Path,
) -> None:
    rental = carry_out(FIRST, tmp_path, mount_path="/volume", can_make=True)
    assert "a new volume will be created and attached" in rental.shown
    assert rental.made == [MADE_VOLUME_ID]
    assert rental.attached == MADE_VOLUME_ID


def test_saying_a_fresh_volume_is_made_elsewhere_means_one_is_made(
    tmp_path: Path,
) -> None:
    rental = carry_out(ELSEWHERE, tmp_path, mount_path="/volume", can_make=True)
    assert "different machine" in rental.shown
    assert "goes on costing storage" in rental.shown
    assert rental.made == [MADE_VOLUME_ID]
    assert rental.attached == MADE_VOLUME_ID


def test_saying_a_fresh_volume_was_asked_for_means_one_is_made(
    tmp_path: Path,
) -> None:
    rental = carry_out(BY_REQUEST, tmp_path, mount_path="/volume", can_make=True)
    assert "you asked for a fresh one" in rental.shown
    assert rental.made == [MADE_VOLUME_ID]
    assert rental.attached == MADE_VOLUME_ID


def test_saying_there_is_no_cache_means_nothing_is_made_or_attached(
    tmp_path: Path,
) -> None:
    rental = carry_out(VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME), tmp_path)
    assert "Volume: none" in rental.shown
    assert "No persistent volume will be attached" in rental.shown
    assert rental.made == []
    assert rental.attached is None
    assert "volume_info" not in rental.sent
