#!/usr/bin/env python3
# Check an unreadable answer stops a destroy of an acknowledged instance.
"""Nothing is sent or changed on a listing or read that cannot be parsed."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, GONE, LISTING, LIVE, deletes
from destroy_ledger import deletions, recorded
from destroy_records import instance
from fake_transport import ok
from library_api_support import answering, session_at
from port_support import at

from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy, destroy
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.types import PresenceUnknownError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

BROKEN = ok('{"instances": []}')
POLICY = DestroyPolicy(DeleteBudget(2, 5), None, lambda _: None)


@pytest.fixture
def place(installed_site: Site) -> Site:
    """Leave instance 9 acknowledged and still listed."""
    instance(installed_site)
    listed = (LISTING, LISTING, LISTING)
    session, _ = session_at(installed_site, LIVE, LIVE, DELETED, *listed)
    with pytest.raises(AcknowledgedError):
        destroy(session, at(), answering("yes"), POLICY)
    return installed_site


@pytest.mark.parametrize(
    ("answers", "error"),
    [
        ((GONE, LISTING, GONE, BROKEN), PresenceUnknownError),
        ((LIVE, GONE, BROKEN), PresenceUnknownError),
        ((BROKEN,), VastApiError),
    ],
    ids=["listing after a live preview", "listing under the lock", "single read"],
)
def test_nothing_is_sent_or_changed(
    place: Site, answers: tuple[Answer, ...], error: type[Exception]
) -> None:
    session, wire = session_at(place, *answers)
    with pytest.raises(error):
        destroy(session, at(), answering("yes"), POLICY)
    assert len(wire.requests) == len(answers)
    assert deletes(wire.requests) == []
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert recorded(place) == (("instance", "9"),)
