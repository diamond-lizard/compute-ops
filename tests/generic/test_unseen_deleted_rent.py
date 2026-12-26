#!/usr/bin/env python3
# Check the look before a rental for a never shown instance.
"""A real failed rental, then a real rent run; only the providers are scripted."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, LIVE, UNKNOWN
from key_sight_support import SEES, UNSHOWN, sighted_as
from rent_lifecycle_support import Voices, rent_at, rows
from restore_preflight_support import active_database, damage
from sighting_support import seen_ids, unseen
from test_unseen_cleanup import DISK, MACHINE
from unseen_deleted_support import NEVER, stuck

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent_types import Status
from compute_ops.core.rent_unseen import look_for_unseen
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.deletion_types import Presence

MISFIT = "UPDATE resource SET native_id = '8' WHERE kind = 'instance'"
RESOURCES = "SELECT native_id FROM resource"


def test_the_look_settles_it_and_the_rental_reaches_its_question(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place, port = stuck(tmp_path)
    port.after = ABSENT
    capsys.readouterr()
    voices = Voices(place.bound.root, {"consent": "no"})
    done = rent_at(place, voices, advance=False)
    assert done.status is Status.DECLINED
    assert [who for who, _ in voices.asked] == ["consent"]
    assert port.sends == [MACHINE, DISK]
    assert (unseen(place.access.root), rows(place.bound.root, RESOURCES)) == ([], [])
    assert capsys.readouterr().err.count(f"{NEVER}4242") == 1


def test_an_unreadable_listing_still_blocks_the_rental(tmp_path: Path) -> None:
    place, port = stuck(tmp_path)
    done = rent_at(place, Voices(place.bound.root))
    assert done.status is Status.BLOCKED
    assert "never shown instance vast:4242" in done.detail
    assert (port.sends, unseen(place.access.root)) == ([MACHINE], ["4242"])


@pytest.mark.parametrize(
    ("reply", "after", "sighted", "misfit"),
    [
        (Reply.DELETED, UNKNOWN, SEES, False),
        (Reply.DELETED, ABSENT, UNSHOWN, False),
        (Reply.NOT_FOUND, ABSENT, SEES, False),
        (Reply.DELETED, ABSENT, SEES, True),
    ],
    ids=["unread", "unproven key", "not acknowledged", "misfit record"],
)
def test_the_look_leaves_it_pending(  # noqa: PLR0913
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    reply: Reply,
    after: Presence,
    *,
    sighted: bool,
    misfit: bool,
) -> None:
    place, port = stuck(tmp_path, reply)
    port.after = after
    if misfit:
        damage(active_database(place.bound.root), MISFIT)
    sends = list(port.sends)
    resolve = {"vast": Resolved(port, sighted_as(place.bound, sighted))}.get
    with writer(place.access.root) as owner:
        left = look_for_unseen(owner, place.access, resolve).before
    assert [item.instance.native_id for item in left] == ["4242"]
    assert (port.sends, unseen(place.access.root)) == (sends, ["4242"])
    assert NEVER not in capsys.readouterr().err


def test_a_listed_one_is_recorded_and_stops_the_rental(tmp_path: Path) -> None:
    place, port = stuck(tmp_path)
    port.after = LIVE
    done = rent_at(place, Voices(place.bound.root))
    assert done.status is Status.BLOCKED
    assert "for the first time" in done.detail
    assert seen_ids(place.access.root) == ["4242"]
