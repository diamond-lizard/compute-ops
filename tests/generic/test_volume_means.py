"""Tests that a rental refuses to state what it could not carry out.

An intent is only honest if the means of acting on it are there, so the means
are checked before the operator is asked rather than discovered afterwards, and
means an intent has no use for are refused rather than quietly ignored --- a
caller supplying those believes something other than what is about to be shown.

The cacheless case is also here, because "correct" for it means the creation
request carries no volume section at all: an absence, which is exactly what a
test reading only the sentence shown would miss.
"""

import io
import json
from typing import TYPE_CHECKING, Any

import pytest
from fake_access import access_in
from fake_client import scripted_client
from fake_rental import CREATED, offer_answer, request, terms
from fake_transport import ScriptedTransport, ok

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.volume_action import VolumeMeansError
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from pathlib import Path

NO_CACHE = VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME)
REUSE = VolumePlan(VolumeIntent.REUSE, existing_volume_id=9, existing_machine_id=20)


def refused(plan: VolumePlan, parent: Path, **means: Any) -> None:  # noqa: ANN401
    """Confirm a rental is refused, having created nothing and rented nothing."""
    access, _, _ = access_in(parent)
    transport = ScriptedTransport([ok(offer_answer())])
    with pytest.raises(VolumeMeansError):
        rent_named_offer(
            scripted_client(transport),
            access,
            request(volume_plan=plan, **means),
            Confirmation(given_in_advance=True, output=io.StringIO()),
        )
    assert len(transport.requests) == 1


def test_saying_there_is_no_cache_means_no_volume_is_attached(
    tmp_path: Path,
) -> None:
    access, _, _ = access_in(tmp_path)
    answers = [ok(offer_answer()), ok(offer_answer()), ok(CREATED)]
    transport = ScriptedTransport(answers)
    shown = io.StringIO()
    rent_named_offer(
        scripted_client(transport),
        access,
        request(volume_plan=NO_CACHE),
        Confirmation(given_in_advance=True, output=shown),
    )
    assert "Volume: none" in shown.getvalue()
    assert "volume_info" not in json.loads(transport.requests[2].body or b"{}")


def test_promising_a_volume_with_no_way_to_make_one_rents_nothing(
    tmp_path: Path,
) -> None:
    refused(VolumePlan(VolumeIntent.CREATE_VOLUME), tmp_path, mount_path="/volume")


def test_promising_a_volume_with_nowhere_to_mount_it_rents_nothing(
    tmp_path: Path,
) -> None:
    refused(VolumePlan(VolumeIntent.CREATE_VOLUME), tmp_path)


def test_promising_to_reuse_while_able_to_create_rents_nothing(
    tmp_path: Path,
) -> None:
    refused(REUSE, tmp_path, mount_path="/volume", terms=terms(volume=True))


def test_promising_to_reuse_a_volume_that_is_not_named_rents_nothing(
    tmp_path: Path,
) -> None:
    refused(VolumePlan(VolumeIntent.REUSE), tmp_path, mount_path="/volume")


def test_saying_there_is_no_cache_while_able_to_make_one_rents_nothing(
    tmp_path: Path,
) -> None:
    refused(NO_CACHE, tmp_path, mount_path="/volume", terms=terms(volume=True))


def test_refusing_says_which_intent_could_not_be_carried_out() -> None:
    error = VolumeMeansError(VolumeIntent.REUSE, "names no volume to reuse")
    assert "reuse" in str(error)
    assert "Nothing has been rented" in str(error)
