#!/usr/bin/env python3
# Check a failed rental's volume is sent its delete before absence closes it.
"""Real state and cleanup; the provider port and wire are scripted."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from create_attempt_support import Lookup
from creation_support import started
from destroy_answers import UNLISTED
from destroy_resume_support import KindPort
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from forget_support import agreed
from port_support import at
from rental_charge_support import assessed, resolving
from rental_recovery_support import drive, tries

from compute_ops.core.deletion_port import RefusedError, Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteBudget, Presence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.volume_preview import volume_preview_for

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

VOLUME = ("volume", "11")


def stranded(place: Site) -> None:
    """Fail a rental after its volume, with that volume unreadable, so unsent."""
    port = KindPort([Presence.UNKNOWN])
    with started(place.bound, FRESH) as run:
        run.confirm("11")
        drive(run, place.bound, Lookup([]), port)
    assert tries(place.bound) == []


def test_cleanup_sends_an_owed_delete_for_an_unlisted_volume(
    installed_site: Site,
) -> None:
    port = KindPort([Presence.ABSENT], [Sent(Reply.DELETED)])
    with started(installed_site.bound, FRESH) as run:
        run.confirm("11")
        result, _ = drive(run, installed_site.bound, Lookup([]), port)
    assert port.sends == [VOLUME]
    assert [found.status for found in result.results] == [Status.DELETED]


def test_once_answered_the_absence_of_a_volume_closes_it(
    installed_site: Site,
) -> None:
    refused = KindPort([Presence.ABSENT], [Sent(Reply.REFUSED)])
    later = KindPort([Presence.ABSENT])
    with started(installed_site.bound, FRESH) as run:
        run.confirm("11")
        drive(run, installed_site.bound, Lookup([]), refused)
        drive(run, installed_site.bound, Lookup([]), later)
    assert (refused.sends, later.sends) == ([VOLUME], [])
    assert [reply for _, _, reply in tries(installed_site.bound)] == ["refused"]


def test_a_charge_review_does_not_take_an_owed_volume_as_gone(
    installed_site: Site,
) -> None:
    stranded(installed_site)
    port = KindPort([Presence.ABSENT])
    found = assessed(installed_site, resolving(installed_site, port))
    seen = {item.fact.kind: item.presence for item in found.items}
    assert seen == {ResourceKind.VOLUME: Presence.UNKNOWN}
    assert port.sends == []


@pytest.mark.parametrize("reply", [Reply.DELETED, Reply.REFUSED])
def test_an_explicit_destroy_shows_and_sends_the_owed_volume_delete(
    installed_site: Site, reply: Reply
) -> None:
    stranded(installed_site)
    client = scripted_client(ScriptedTransport([UNLISTED]))
    preview = volume_preview_for(client, installed_site.access, 11)
    assert (preview.unlisted, preview.absent) == (True, False)
    assert "does not currently list this volume" in preview.detail
    port = KindPort([Presence.ABSENT], [Sent(reply)])
    plan = Plan(agreed(), DeleteBudget(3, 1), lambda _: None)
    goal = at("11", ResourceKind.VOLUME)
    if reply is Reply.DELETED:
        destroy(port, installed_site.access, goal, preview, plan)
    else:
        with pytest.raises(RefusedError):
            destroy(port, installed_site.access, goal, preview, plan)
    assert port.sends == [VOLUME]
