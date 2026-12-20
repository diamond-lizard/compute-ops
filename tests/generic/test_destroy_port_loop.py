#!/usr/bin/env python3
# Check the retry loop through a neutral port: a look and a wait before each retry.
"""An unsettled send never earns a second send on stale evidence."""

from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions, recorded, try_outcomes
from destroy_records import instance
from port_support import Port, at
from shown_support import shown

from compute_ops.core.deletion_port import PresenceUnknownError, RefusedError, Sent
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

PENDING = (("instance", "9", "pending"),)
LOST = Sent(Reply.UNKNOWN)


def run(place: Site, port: Port, tries: int = 3) -> None:
    destroy(port, place.access, at(), shown(place), place.plan(tries))


def test_an_unknown_reply_without_an_error_waits_and_finds_absence(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    port = Port([Presence.LIVE, Presence.ABSENT], [LOST, Sent(Reply.DELETED)])
    run(place, port)
    assert place.naps.waits == [5.0]
    assert port.looked == [("9", False), ("9", False), ("9", True)]
    assert (len(port.sent), try_outcomes(place)) == (1, ("uncertain",))
    assert deletions(place) == (("instance", "9", "gone"),)


def test_an_unknown_reply_then_unknown_evidence_sends_no_second_request(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    port = Port([Presence.LIVE, Presence.UNKNOWN], [LOST, Sent(Reply.DELETED)])
    with pytest.raises(PresenceUnknownError, match="no further request"):
        run(place, port)
    assert (len(port.sent), place.naps.waits) == (1, [5.0])
    assert (deletions(place), try_outcomes(place)) == (PENDING, ("uncertain",))


def test_not_found_is_corroborated_only_by_a_complete_listing(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    missing = Sent(Reply.NOT_FOUND, LookupError("404"))
    port = Port([Presence.LIVE, Presence.UNKNOWN], [missing])
    with pytest.raises(LookupError, match="404"):
        run(place, port, tries=1)
    assert port.looked[-1] == ("9", True)
    assert try_outcomes(place) == ("uncertain",)
    assert recorded(place) == (("instance", "9"),)
    run(place, Port([Presence.LIVE, Presence.ABSENT], [missing]), tries=1)
    assert try_outcomes(place) == ("uncertain", "confirmed")
    assert sorted(deletions(place)) == [
        ("instance", "9", "deleted"),
        ("instance", "9", "exhausted"),
    ]
    assert recorded(place) == ()


def test_a_refusal_without_a_reason_still_stops_and_keeps_the_budget(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    port = Port([Presence.LIVE], [Sent(Reply.REFUSED), Sent(Reply.DELETED)])
    with pytest.raises(RefusedError, match="instance vast:9"):
        run(place, port)
    assert (len(port.sent), place.naps.waits) == (1, [])
    assert (deletions(place), try_outcomes(place)) == (PENDING, ("refused",))
