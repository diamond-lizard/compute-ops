#!/usr/bin/env python3
# Check destroy commands around an unseen instance.
"""Real commands and state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, DESTROY_VOLUME, desk, sent
from destroy_answers import DELETED, EMPTY, GONE, LISTED
from destroy_ledger import deletions, recorded
from destroy_records import instance, reused_rental
from destroy_support import site
from fake_transport import ok
from sighting_support import unseen

if TYPE_CHECKING:
    from pathlib import Path


def test_an_unlisted_unseen_instance_is_sent_to_and_settled(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    at = desk(place, tmp_path, GONE, GONE, EMPTY, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "does not currently show" in done.stderr
    assert done.stderr.count("never showed instance vast:9") == 1
    assert "Destroyed" in done.stdout
    assert sent(at) == ["/api/v0/instances/9/"]
    assert (unseen(place.access.root), recorded(place)) == ([], ())


def test_with_an_unreadable_listing_it_is_reported_pending(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    broken = ok('{"instances": []}')
    at = desk(place, tmp_path, GONE, GONE, EMPTY, DELETED, broken, broken)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    for text in ("does not currently show", "/hour", "acknowledged", "never shown"):
        assert text in done.stderr
    assert "forget" not in done.stderr
    assert "Destroyed" not in done.stdout
    assert sent(at) == ["/api/v0/instances/9/"]
    assert unseen(place.access.root) == ["9"]


def test_declining_it_sends_nothing(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    at = desk(place, tmp_path, GONE)
    at.replies = ["no"]
    assert at.invoke(DESTROY, "vast:9").exit_code == 1
    assert (sent(at), deletions(place)) == ([], ())


def test_destroying_its_volume_warns_before_asking(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    reused_rental(place, unseen=True)
    at = desk(place, tmp_path, LISTED)
    at.replies = ["no"]
    done = at.invoke(DESTROY_VOLUME, "vast:11")
    assert "Warning" in done.stderr
    assert "instance vast:9" in done.stderr
    assert (len(at.prompts), sent(at)) == (1, [])
