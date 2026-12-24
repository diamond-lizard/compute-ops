#!/usr/bin/env python3
# Check how a destruction ends when its answer is refused, missing or lost.
"""Each outcome is settled as exactly what it proved, and nothing more."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import BUSY, DELETED, EMPTY, GONE, LISTING, LIVE, MISSING, deletes
from destroy_ledger import deletions, recorded, try_outcomes, try_replies
from destroy_records import instance
from destroy_support import destroy_instance, site
from destroy_transports import Crashing
from fake_transport import ScriptedTransport, lost_connection

from compute_ops.providers.vast.vast_errors import ApiStatusError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


PATH = "/api/v0/instances/9/"


def test_a_target_that_vanished_while_unclear_is_left_gone_not_forgotten(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    transport = ScriptedTransport([LIVE, lost_connection(), GONE, EMPTY])
    destroy_instance(place, transport)
    assert deletes(transport.requests) == [PATH]
    assert deletions(place) == (("instance", "9", "gone"),)
    assert recorded(place) == (("instance", "9"),)


def test_a_refusal_is_raised_and_a_later_run_continues_the_same_budget(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    with pytest.raises(ApiStatusError, match="400"):
        destroy_instance(place, ScriptedTransport([LIVE, BUSY]), place.plan(tries=3))
    assert try_outcomes(place) == ("refused",)
    assert deletions(place) == (("instance", "9", "pending"),)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]), place.plan(9))
    assert try_outcomes(place) == ("refused", "uncertain")
    assert try_replies(place) == ("refused", "deleted")
    assert deletions(place) == (("instance", "9", "deleted"),)


def test_not_found_counts_only_with_a_listing_that_shows_absence(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    destroy_instance(place, ScriptedTransport([LIVE, MISSING, EMPTY]))
    assert deletions(place) == (("instance", "9", "deleted"),)
    assert recorded(place) == ()
    other = site(tmp_path / "other")
    instance(other)
    transport = ScriptedTransport([LIVE, MISSING, LISTING])
    with pytest.raises(ApiStatusError, match="404"):
        destroy_instance(other, transport, other.plan(tries=1))
    assert try_outcomes(other) == ("uncertain",)
    assert recorded(other) == (("instance", "9"),)


def test_an_interrupted_send_is_never_replayed_only_rechecked_and_recharged(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    crashing = Crashing([LIVE])
    with pytest.raises(RuntimeError, match="killed"):
        destroy_instance(place, crashing)
    assert try_outcomes(place) == ("in_flight",)
    again = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance(place, again)
    assert deletes(again.requests) == [PATH]
    assert try_outcomes(place) == ("uncertain", "uncertain")
    assert try_replies(place) == ("interrupted", "deleted")
    assert deletions(place) == (("instance", "9", "deleted"),)


def test_a_single_null_after_a_not_found_is_not_a_listing_of_absence(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place)
    transport = ScriptedTransport([LIVE, MISSING, GONE])
    with pytest.raises(ApiStatusError, match="404"):
        destroy_instance(place, transport, place.plan(tries=1))
    assert try_outcomes(place) == ("uncertain",)
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert recorded(place) == (("instance", "9"),)
