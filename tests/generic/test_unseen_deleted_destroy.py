#!/usr/bin/env python3
# Check an explicit destroy whose own delete is acknowledged and then looked for.
"""Real state and the real destroy path; only the provider port is scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE, SEND
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_resume_support import KindPort
from destroy_support import site
from key_sight_support import UNSHOWN, turning
from port_support import at
from shown_support import shown
from sighting_support import seen_ids, unseen
from unseen_deleted_support import NEVER, unconfirmed

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.state.delete_evidence import Reply

if TYPE_CHECKING:
    from pathlib import Path

DELETED = (("instance", "9", "deleted"),)
PENDING = (("instance", "9", "exhausted"),)
MISSED = Sent(Reply.NOT_FOUND)


@pytest.mark.parametrize(("replies", "waits"), [([ACK], [5]), ([MISSED, ACK], [5, 5])])
def test_an_acknowledged_delete_and_an_absent_listing_settle_it(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    replies: list[Sent],
    waits: list[int],
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    preview = replace(shown(place), unlisted=True)
    port = KindPort([ABSENT], list(replies))
    assert destroy(port, place.access, at(), preview, place.plan(2, 5)) is False
    assert (port.sends, place.naps.waits) == ([SEND] * len(replies), waits)
    assert (unseen(place.access.root), recorded(place)) == ([], ())
    assert deletions(place) == DELETED
    assert capsys.readouterr().err.count(f"{NEVER}9") == 1


def test_a_key_which_may_not_see_it_stays_pending_without_a_wait(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    place = replace(place, access=turning(place.bound, UNSHOWN))
    preview = replace(shown(place), unlisted=True)
    port = KindPort([ABSENT], [ACK])
    with pytest.raises(UnseenPendingError) as raised:
        destroy(port, place.access, at(), preview, place.plan())
    assert raised.value.acknowledged
    assert port.calls[-1] == ("send", *SEND)
    assert (place.naps.waits, unseen(place.access.root)) == ([], ["9"])
    assert deletions(place) == PENDING


def test_a_listing_which_shows_it_records_the_sighting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    preview = replace(shown(place), unlisted=True)
    port = KindPort([ABSENT, ABSENT, LIVE], [ACK])
    with pytest.raises(AcknowledgedError):
        destroy(port, place.access, at(), preview, place.plan())
    assert (unseen(place.access.root), seen_ids(place.access.root)) == ([], ["9"])
    assert (deletions(place), port.sends, place.naps.waits) == (PENDING, [SEND], [5, 5])
    assert NEVER not in capsys.readouterr().err


def test_shown_and_then_absent_it_is_settled_as_a_seen_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    preview = replace(shown(place), unlisted=True)
    port = KindPort([ABSENT, ABSENT, LIVE, ABSENT], [ACK])
    destroy(port, place.access, at(), preview, place.plan())
    assert (deletions(place), recorded(place)) == (DELETED, ())
    assert NEVER not in capsys.readouterr().err


def test_an_unreadable_listing_after_the_acknowledgement_leaves_it_pending(
    tmp_path: Path,
) -> None:
    place = unconfirmed(tmp_path)
    assert (unseen(place.access.root), deletions(place)) == (["9"], PENDING)
    assert place.naps.waits == [5, 5]
