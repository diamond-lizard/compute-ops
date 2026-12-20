#!/usr/bin/env python3
# Check destroying a target that vanished never sends, and says why it stopped.
"""A volume is closed out like an instance; a vanished-then-back target is refused."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import BUSY, GONE, LISTED, LIVE, UNLISTED, deletes
from destroy_gone_support import interrupted, vanished_preview
from destroy_ledger import deletions
from destroy_records import instance
from destroy_recovery_support import asked, destroy_interactively, restored_site
from destroy_support import destroy_instance, destroy_volume, site
from destroy_transports import Crashing
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from recovery_site_checks import require_settled_site
from resource_fixtures import adopted

from compute_ops.core.destruction import VolumeAbsentError
from compute_ops.core.state.schema import StateError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.vast_errors import ApiStatusError
from compute_ops.providers.vast.volume_preview import volume_preview_for

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def test_a_gone_volume_with_a_pending_deletion_is_closed_without_a_send(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    tool = replace(DEFAULT_TOOL_IDENTITY, command_name="example-admin")
    place = replace(place, access=replace(place.access, tool=tool))
    adopted(place.bound, "11", ResourceKind.VOLUME)
    with pytest.raises(RuntimeError, match="killed"):
        destroy_volume(place, Crashing([LISTED]))
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.absent
    transport = ScriptedTransport([UNLISTED])
    with pytest.raises(
        VolumeAbsentError, match="pending deletion is now closed"
    ) as gone:
        destroy_volume(place, transport, preview=preview)
    assert "example-admin forget --volume vast:11" in str(gone.value)
    assert deletes(transport.requests) == []
    assert deletions(place) == (("volume", "11", "gone"),)


def test_a_refused_try_under_recovery_is_closed_when_the_target_vanishes(
    tmp_path: Path,
) -> None:
    place, _ = restored_site(tmp_path)
    with pytest.raises(ApiStatusError, match="400"):
        destroy_interactively(place, ScriptedTransport([LIVE, BUSY]))
    assert deletions(place) == (("instance", "9", "pending"),)
    with pytest.raises(StateError, match="Unfinished work"):
        require_settled_site(place)
    preview = vanished_preview(place, [GONE])
    transport = ScriptedTransport([GONE])
    with pytest.raises(InstanceAbsentError, match="pending deletion is now closed"):
        destroy_instance(place, transport, asked(place), preview=preview)
    assert deletes(transport.requests) == []
    assert deletions(place) == (("instance", "9", "gone"),)
    require_settled_site(place)


def test_a_gone_instance_with_nothing_pending_is_refused_and_names_forget(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    with pytest.raises(InstanceAbsentError, match="nothing to destroy") as raised:
        vanished_preview(place, [GONE])
    assert "compute-ops forget --instance vast:9" in str(raised.value)
    assert deletions(place) == ()


def test_a_target_that_reappears_after_a_gone_preview_is_not_destroyed(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    interrupted(place)
    preview = vanished_preview(place, [GONE])
    transport = ScriptedTransport([LIVE])
    with pytest.raises(StateError, match="Local state changed"):
        destroy_instance(place, transport, preview=preview)
    assert deletes(transport.requests) == []
    assert deletions(place) == (("instance", "9", "pending"),)
