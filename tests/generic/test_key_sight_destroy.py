#!/usr/bin/env python3
# Check how a destroy judges a key whose sight differs after the answer.
"""A close without a send needs the warning's sight; a send is never held back."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY, GONE, LIVE, NOW, deletes
from destroy_gone_support import interrupted
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_resume_support import KindPort
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from key_sight_support import (
    LOST,
    SEES,
    UNSHOWN,
    acknowledged,
    previewed,
    turning,
)
from port_support import Port, at

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.verified_account import UNSEEN_INSTANCES_WARNING
from compute_ops.providers.vast.destroy_send import VastDeletionPort
from compute_ops.providers.vast.instance_preview import instance_preview_for

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_support import Site


@pytest.mark.parametrize(
    "left", [interrupted, acknowledged], ids=["pending", "acknowledged"]
)
def test_no_deletion_is_closed_once_the_key_stops_passing(
    installed_site: Site, left: Callable[[Site], None]
) -> None:
    left(installed_site)
    before = deletions(installed_site)
    access = turning(installed_site.bound, SEES, UNSHOWN)
    preview = previewed(access, GONE, EMPTY)
    assert preview.absent
    port = Port([Presence.ABSENT])
    with pytest.raises(StateError, match=LOST):
        destroy(port, access, at(), preview, installed_site.plan())
    assert port.sent == []
    assert deletions(installed_site) == before
    assert recorded(installed_site) == (("instance", "9"),)


def test_a_listed_acknowledged_instance_waits_for_a_warned_question(
    installed_site: Site,
) -> None:
    acknowledged(installed_site)
    before = deletions(installed_site)
    access = turning(installed_site.bound, UNSHOWN)
    wire = ScriptedTransport([LIVE, GONE, EMPTY])
    client = scripted_client(wire)
    preview = instance_preview_for(client, access, 9, NOW)
    port, plan = VastDeletionPort(client), installed_site.plan()
    with pytest.raises(StateError, match=LOST):
        destroy(port, access, at(), preview, plan)
    assert (deletes(wire.requests), wire.answers) == ([], [])
    assert deletions(installed_site) == before
    assert recorded(installed_site) == (("instance", "9"),)
    wire.answers = [GONE, EMPTY, EMPTY]
    asked = instance_preview_for(client, access, 9, NOW)
    assert UNSEEN_INSTANCES_WARNING in asked.detail
    assert destroy(port, access, at(), asked, plan)
    assert deletes(wire.requests) == []
    assert recorded(installed_site) == ()


def test_a_delete_is_still_sent_once_the_key_stops_passing(
    installed_site: Site,
) -> None:
    instance(installed_site)
    access = turning(installed_site.bound, SEES, UNSHOWN)
    preview = previewed(access, LIVE)
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    assert not destroy(port, access, at(), preview, installed_site.plan())
    assert port.sends == [("instance", "9")]
    assert recorded(installed_site) == ()
