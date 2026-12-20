#!/usr/bin/env python3
# Check volume deletion warnings with make pytest.
"""Volume destruction previews distinguish known and unclaimed volumes."""

from typing import TYPE_CHECKING

from destroy_answers import LISTED, UNLISTED
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from resource_fixtures import adopted

from compute_ops.core.destroy_preview import UNCLAIMED
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.volume_preview import volume_preview_for

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_unclaimed_unlisted_volume_warns_of_data_loss(installed_site: Site) -> None:
    place = installed_site
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.label == UNCLAIMED
    assert preview.what == "volume 11"
    assert "does not list it" in preview.detail
    assert "permanently erases all its data" in preview.detail


def test_an_unrecorded_volume_still_names_the_machine_vast_ai_reports(
    installed_site: Site,
) -> None:
    place = installed_site
    client = scripted_client(ScriptedTransport([LISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.label == UNCLAIMED
    assert "on machine 20" in preview.detail


def test_a_claimed_volume_names_its_live_machine(installed_site: Site) -> None:
    place = installed_site
    recorded = adopted(place.bound, "11", ResourceKind.VOLUME)
    client = scripted_client(ScriptedTransport([LISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.label == recorded.target.label
    assert "machine 20" in preview.detail
    assert "permanently erases all its data" in preview.detail


def test_a_recorded_volume_the_account_does_not_list_has_no_machine(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "11", ResourceKind.VOLUME)
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert "does not list it, so its machine is unknown" in preview.detail
    assert "on machine" not in preview.detail
    assert not preview.absent


def test_an_instance_with_the_same_number_is_not_mistaken_for_the_volume(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "11", ResourceKind.INSTANCE)
    client = scripted_client(ScriptedTransport([LISTED]))
    assert volume_preview_for(client, place.access, 11).label == UNCLAIMED
