#!/usr/bin/env python3
# Check destroying a target that vanished never sends, and says why it stopped.
"""A volume is closed out like an instance; a vanished-then-back target is refused."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import BUSY, EMPTY, GONE, LISTING, LIVE, UNLISTED, deletes
from destroy_gone_support import interrupted, vanished_preview
from destroy_ledger import deletions
from destroy_records import instance
from destroy_recovery_support import asked, destroy_interactively, restored_site
from destroy_support import destroy_instance, site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from port_support import Port, at, pending_volume
from recovery_site_checks import require_settled_site

from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.destroy_gone import absent
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.vast_errors import ApiStatusError
from compute_ops.providers.vast.volume_preview import volume_preview_for

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

VOLUME = ResourceKind.VOLUME


def test_a_gone_volume_with_a_pending_deletion_is_closed_without_a_send(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    pending_volume(place)
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, place.access, 11)
    assert preview.absent
    port = Port([Presence.ABSENT])
    with pytest.raises(TargetGoneError) as gone:
        destroy(port, place.access, at("11", VOLUME), preview, place.plan())
    said = str(absent(VOLUME, 11, "example-admin", closed=gone.value.closed))
    assert "pending deletion is now closed" in said
    assert "example-admin forget --volume vast:11" in said
    assert (port.sent, deletions(place)) == ([], (("volume", "11", "gone"),))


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
    transport = ScriptedTransport([EMPTY])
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
    transport = ScriptedTransport([LISTING])
    with pytest.raises(StateError, match="Local state changed"):
        destroy_instance(place, transport, preview=preview)
    assert deletes(transport.requests) == []
    assert deletions(place) == (("instance", "9", "pending"),)
