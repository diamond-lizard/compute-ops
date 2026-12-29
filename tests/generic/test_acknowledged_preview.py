#!/usr/bin/env python3
# Check the real preview and recheck when one read and the listing disagree.
"""A still listed instance can always be sent a new delete, with make pytest."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, GONE, LISTING, LIVE, deletes
from destroy_ledger import deletions, recorded
from destroy_records import instance
from fake_transport import ok
from library_api_support import answering, session_at
from port_support import at

from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy, destroy
from compute_ops.types import PresenceUnknownError, StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

PATH = "/api/v0/instances/9/"
BROKEN = ok('{"instances": []}')
POLICY = DestroyPolicy(DeleteBudget(2, 5), None, lambda _: None)


def run(place: Site, *answers: Answer) -> list[str]:
    """Destroy instance 9 through the supported call; return the deletes sent."""
    session, wire = session_at(place, *answers)
    destroy(session, at(), answering("yes"), POLICY)
    assert len(wire.requests) == len(answers)
    return deletes(wire.requests)


@pytest.fixture
def place(installed_site: Site) -> Site:
    """Leave instance 9 acknowledged and still listed."""
    instance(installed_site)
    with pytest.raises(AcknowledgedError):
        run(installed_site, LIVE, LIVE, DELETED, LISTING, LISTING, LISTING)
    return installed_site


@pytest.mark.parametrize(
    "answers",
    [
        (GONE, LISTING, GONE, LISTING, DELETED, EMPTY),
        (LIVE, GONE, LISTING, DELETED, EMPTY),
        (GONE, LISTING, LIVE, DELETED, EMPTY),
    ],
    ids=["both reads gone", "gone at the recheck", "gone at the preview"],
)
def test_a_listed_instance_gets_a_new_delete(
    place: Site, answers: tuple[Answer, ...]
) -> None:
    assert run(place, *answers) == [PATH]
    assert recorded(place) == ()


def test_a_close_is_refused_once_it_is_listed_again(place: Site) -> None:
    with pytest.raises(StateError, match="lists this instance again"):
        run(place, GONE, EMPTY, LISTING)
    assert recorded(place) == (("instance", "9"),)
    assert run(place, GONE, LISTING, GONE, LISTING, DELETED, EMPTY) == [PATH]


def test_one_gone_between_preview_and_recheck_is_settled_unsent(place: Site) -> None:
    assert run(place, LIVE, GONE, EMPTY) == []
    assert deletions(place) == (("instance", "9", "deleted"),)
    assert recorded(place) == ()


def test_an_unreadable_listing_is_unknown_and_changes_nothing(place: Site) -> None:
    with pytest.raises(PresenceUnknownError):
        run(place, GONE, BROKEN)
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert recorded(place) == (("instance", "9"),)
