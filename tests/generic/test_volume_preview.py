#!/usr/bin/env python3
# Check volume deletion warnings with make pytest.
"""Volume destruction previews distinguish known and unclaimed volumes."""

from typing import TYPE_CHECKING

from destroy_answers import LISTED, UNLISTED
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from resource_fixtures import adopted

from vast_engine.destroy_preview import UNCLAIMED
from vast_engine.identity import ResourceKind
from vast_engine.volume_preview import volume_preview_for

if TYPE_CHECKING:
    from pathlib import Path


def test_unclaimed_unlisted_volume_warns_of_data_loss(tmp_path: Path) -> None:
    place = site(tmp_path)
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.label == UNCLAIMED
    assert preview.what == "volume 11"
    assert "does not list it" in preview.detail
    assert "permanently erases all its data" in preview.detail


def test_an_unrecorded_volume_still_names_the_machine_vast_ai_reports(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    client = scripted_client(ScriptedTransport([LISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.label == UNCLAIMED
    assert "on machine 20" in preview.detail


def test_a_claimed_volume_names_its_live_machine(tmp_path: Path) -> None:
    place = site(tmp_path)
    recorded = adopted(place.bound, "11", ResourceKind.VOLUME)
    client = scripted_client(ScriptedTransport([LISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.label == recorded.target.label
    assert "machine 20" in preview.detail
    assert "permanently erases all its data" in preview.detail


def test_a_recorded_volume_the_account_does_not_list_has_no_machine(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert "does not list it, so its machine is unknown" in preview.detail
    assert "on machine" not in preview.detail
    assert not preview.absent


def test_an_instance_with_the_same_number_is_not_mistaken_for_the_volume(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.INSTANCE)
    client = scripted_client(ScriptedTransport([LISTED]))
    assert volume_preview_for(client, place.access, 11).label == UNCLAIMED
