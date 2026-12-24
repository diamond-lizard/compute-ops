#!/usr/bin/env python3
# Check that every destruction send is charged before and settled after.
"""A budget is spent one charged send at a time and never rewound or exceeded."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LIVE, deletes
from destroy_ledger import deletions, recorded, try_outcomes, try_replies
from destroy_records import instance
from destroy_support import destroy_instance
from destroy_transports import Charged
from fake_transport import ScriptedTransport, lost_connection

from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


PATH = "/api/v0/instances/9/"


def test_a_try_is_charged_before_the_send_and_settled_after_it(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    transport = Charged(place, [LIVE, DELETED, EMPTY])
    destroy_instance(place, transport)
    assert transport.seen == [("in_flight",)]
    assert try_outcomes(place) == ("uncertain",)
    assert try_replies(place) == ("deleted",)
    assert deletions(place) == (("instance", "9", "deleted"),)
    assert recorded(place) == ()


def test_an_unknown_outcome_is_unclear_and_exhaustion_stops_before_a_send(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    transport = ScriptedTransport([LIVE, lost_connection(), DELETED])
    with pytest.raises(AmbiguousOutcomeError, match="cannot tell"):
        destroy_instance(place, transport, place.plan(tries=1))
    assert deletes(transport.requests) == [PATH]
    assert len(transport.answers) == 1
    assert try_outcomes(place) == ("uncertain",)
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert recorded(place) == (("instance", "9"),)
    assert place.naps.waits == []


def test_a_second_try_follows_a_wait_and_a_fresh_look(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    transport = Charged(place, [LIVE, lost_connection(), LIVE, DELETED, EMPTY])
    destroy_instance(place, transport, place.plan(tries=2, wait=7))
    assert transport.seen == [("in_flight",), ("uncertain", "in_flight")]
    assert try_outcomes(place) == ("uncertain", "uncertain")
    assert try_replies(place) == ("unknown", "deleted")
    assert place.naps.waits == [7.0, 7.0]
    assert recorded(place) == ()
