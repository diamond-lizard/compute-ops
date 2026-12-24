#!/usr/bin/env python3
# Check destruction through a scripted neutral port, with no provider behind it.
"""Opaque IDs, crossed answers and unknown evidence; one send per charged try."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions, recorded, try_outcomes, try_replies
from destroy_records import instance
from port_support import Port, at
from shown_support import shown
from state_fixtures import ScriptedOwner
from state_support import ACCOUNT

from compute_ops.core.deletion_port import PresenceUnknownError, Sent
from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_an_opaque_id_is_sent_and_charged_once_per_send(installed_site: Site) -> None:
    place = installed_site
    instance(place, "pod_east:12")
    lost = Sent(Reply.UNKNOWN, RuntimeError("lost"))
    port = Port([Presence.LIVE], [lost, Sent(Reply.DELETED)])
    seen = shown(place, vast_id="pod_east:12")
    destroy(port, place.access, at("pod_east:12"), seen, place.plan())
    assert [item.identity.native_id for item in port.sent] == ["pod_east:12"] * 2
    assert try_outcomes(place) == ("uncertain", "uncertain")
    assert try_replies(place) == ("unknown", "deleted")
    assert deletions(place) == (("instance", "pod_east:12", "deleted"),)


def test_a_preview_of_one_target_never_destroys_another(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    port = Port([Presence.LIVE], [Sent(Reply.DELETED)])
    for other in (at("10"), at("9", ResourceKind.VOLUME)):
        with pytest.raises(StateError, match="different resource"):
            destroy(port, place.access, other, shown(place), place.plan())
    assert (port.looked, port.sent, deletions(place)) == ([], [], ())


def test_an_answer_given_to_one_account_is_refused_for_another(
    installed_site: Site,
) -> None:
    other = replace(ACCOUNT, account_id="0002:other")
    owner = ScriptedOwner((ACCOUNT, other))
    place = replace(installed_site, access=replace(installed_site.access, verify=owner))
    instance(place)
    port = Port([Presence.LIVE], [Sent(Reply.DELETED)])
    with pytest.raises(StateError, match="different resource or account"):
        destroy(port, place.access, at(), shown(place), place.plan())
    assert (port.looked, port.sent, deletions(place)) == ([], [], ())


def test_unknown_evidence_sends_nothing_and_records_nothing(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    port = Port([Presence.UNKNOWN])
    with pytest.raises(PresenceUnknownError, match="instance vast:9"):
        destroy(port, place.access, at(), shown(place), place.plan())
    kept = (("instance", "9"),)
    assert (port.sent, deletions(place), recorded(place)) == ([], (), kept)


def test_a_pending_deletion_closes_only_on_listing_evidence(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    crash = Port([Presence.LIVE], [RuntimeError("killed")])
    with pytest.raises(RuntimeError, match="killed"):
        destroy(crash, place.access, at(), shown(place), place.plan())
    gone = replace(shown(place), absent=True)
    unread = Port([Presence.UNKNOWN])
    with pytest.raises(PresenceUnknownError):
        destroy(unread, place.access, at(), gone, place.plan())
    assert unread.looked == [("9", True)]
    assert deletions(place) == (("instance", "9", "pending"),)
    with pytest.raises(TargetGoneError) as raised:
        destroy(Port([Presence.ABSENT]), place.access, at(), gone, place.plan())
    assert raised.value.closed
    assert deletions(place) == (("instance", "9", "gone"),)
    assert recorded(place) == (("instance", "9"),)
