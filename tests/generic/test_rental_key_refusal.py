#!/usr/bin/env python3
# Check that a key not shown to see every instance rents nothing, yet cleans up.
"""Real state and writer; the providers, the proof and the answers are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_resume_support import INSTANCE, KindPort, strand
from port_support import at
from readiness_fakes import VOLUME
from rent_lifecycle_support import Fresh, Voices, rent_at
from rent_preview_support import Scene, preview
from vast_rental_adapter_support import Rig

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.verified_account import UNSEEN_INSTANCES_REFUSAL

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.providers.base.identity import ResourceId


def lose_sight(rig: Rig) -> None:
    """Have the key stop being shown to see every instance from here on."""
    rig.owner.account = replace(rig.bound.account, sees_every_instance=False)


@pytest.mark.parametrize("after", [False, True], ids=["before", "after-consent"])
def test_an_unproven_key_sends_no_create(tmp_path: Path, *, after: bool) -> None:
    rig, asked = Rig(tmp_path), list[Rig]()

    def consented(used: Rig) -> None:
        asked.append(used)
        lose_sight(used)

    if not after:
        lose_sight(rig)
    with pytest.raises(SelectionError) as caught:
        rig.rent(change=consented)
    assert caught.value.reason is Refusal.ACCOUNT
    assert str(caught.value) == UNSEEN_INSTANCES_REFUSAL
    assert len(asked) == int(after)
    assert not rig.wire.sent("PUT")
    assert bool(rig.wire.sent("POST")) is after


def test_an_owed_deletion_is_still_sent_with_such_a_key(installed_site: Site) -> None:
    strand(installed_site, at("9", INSTANCE), tries=3, before=True)
    account = installed_site.bound.account
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    scene = Scene(installed_site.access, account, port=port)
    scene.market.account = replace(account, sees_every_instance=False)
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert UNSEEN_INSTANCES_REFUSAL in found.detail
    assert port.sends == [("instance", "9")]
    assert scene.market.calls == ["access", "access"]


def test_a_rental_which_loses_the_key_still_cleans_up_its_volume(
    tmp_path: Path,
) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    site = Fresh(parent=tmp_path, port=port)

    def made() -> ResourceId:
        unproven = replace(site.bound.account, sees_every_instance=False)
        site.market.account = unproven
        return VOLUME

    site.volumes = [made]
    result = rent_at(site, Voices(site.bound.root))
    assert result.status is Status.FOLLOW_UP
    assert UNSEEN_INSTANCES_REFUSAL in result.detail
    assert (len(site.volume_orders), site.instance_orders) == (1, [])
    assert port.sends == [("volume", VOLUME.native_id)]
