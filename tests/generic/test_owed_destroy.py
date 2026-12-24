#!/usr/bin/env python3
# Check an explicit destroy sends the delete a failed rental still owes.
"""The preview is read from real state; the provider port and wire are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import GONE, NOW
from destroy_resume_support import KindPort
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from forget_support import agreed
from port_support import at
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import go
from test_unseen_cleanup import MACHINE, never_ready
from test_unseen_resend import deletions, interrupted, nap

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteBudget, Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from pathlib import Path


def unread(tmp_path: Path) -> Site:
    """Fail a rental whose cleanup stops before any deletion is recorded."""
    place = Site(parent=tmp_path, port=KindPort([Presence.UNKNOWN]))
    ports = replace(ports_of(place), target=never_ready(sighted=True))
    go(place, plan_of(place), ports)
    assert deletions(place) == ()
    return place


@pytest.mark.parametrize("pending", [True, False], ids=["pending", "unrecorded"])
def test_an_explicit_destroy_shows_and_sends_the_owed_delete(
    tmp_path: Path, *, pending: bool
) -> None:
    place = interrupted(tmp_path, sighted=True) if pending else unread(tmp_path)
    client = scripted_client(ScriptedTransport([GONE]))
    preview = instance_preview_for(client, place.access, 4242, NOW)
    assert (preview.unlisted, preview.absent) == (True, False)
    assert "does not currently show" in preview.detail
    assert "Agreeing sends its delete" in preview.detail
    port = KindPort([Presence.ABSENT], [Sent(Reply.DELETED)])
    plan = Plan(agreed(), DeleteBudget(3, 1), nap)
    closing = replace(preview, unlisted=False, absent=True)
    with pytest.raises(StateError, match="Local state changed"):
        destroy(port, place.access, at("4242"), closing, plan)
    assert port.sends == []
    destroy(port, place.access, at("4242"), preview, plan)
    assert port.sends == [MACHINE]
    assert deletions(place) == (("instance", "4242", "deleted"),)
