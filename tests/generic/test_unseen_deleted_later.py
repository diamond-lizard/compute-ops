#!/usr/bin/env python3
# Check an explicit destroy run after an acknowledged delete which stayed pending.
"""Real state, previews and destroy path; only the provider's answers are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE, SEND
from destroy_answers import EMPTY, GONE
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_resume_support import KindPort
from destroy_support import site
from key_sight_support import UNSHOWN, previewed, turning
from port_support import at
from shown_support import shown
from sighting_support import seen_ids, unseen
from unseen_deleted_support import NEVER, unconfirmed

from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

DELETED = (("instance", "9", "deleted"),)
PENDING = (("instance", "9", "exhausted"),)


@pytest.mark.parametrize("sighted_preview", [True, False])
def test_a_later_run_settles_it_without_a_send(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], *, sighted_preview: bool
) -> None:
    place = unconfirmed(tmp_path)
    capsys.readouterr()
    if sighted_preview:
        preview = previewed(place.access, GONE, EMPTY)
        assert preview.absent
        assert preview.acknowledged
    else:
        preview = previewed(turning(place.bound, UNSHOWN), GONE)
        assert preview.unlisted
    port = KindPort([ABSENT])
    assert destroy(port, place.access, at(), preview, place.plan()) is True
    assert (port.sends, unseen(place.access.root), recorded(place)) == ([], [], ())
    assert {outcome for _, _, outcome in deletions(place)} == {"deleted"}
    assert capsys.readouterr().err.count(f"{NEVER}9") == 1


def test_listed_again_after_a_closing_question_records_the_sighting(
    tmp_path: Path,
) -> None:
    place = unconfirmed(tmp_path)
    preview = previewed(place.access, GONE, EMPTY)
    port = KindPort([LIVE])
    with pytest.raises(StateError, match="which it had never shown"):
        destroy(port, place.access, at(), preview, place.plan())
    assert (port.sends, seen_ids(place.access.root)) == ([], ["9"])
    assert deletions(place) == PENDING


def test_interrupted_after_the_acknowledgement_a_next_run_settles_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    preview = replace(shown(place), unlisted=True)

    def die(_: float) -> None:
        raise KeyboardInterrupt

    port = KindPort([ABSENT], [ACK])
    plan = replace(place.plan(), sleep=die)
    with pytest.raises(KeyboardInterrupt):
        destroy(port, place.access, at(), preview, plan)
    assert (port.sends, deletions(place)) == ([SEND], PENDING)
    assert unseen(place.access.root) == ["9"]
    assert NEVER not in capsys.readouterr().err
    later = KindPort([ABSENT])
    preview = previewed(place.access, GONE, EMPTY)
    assert destroy(later, place.access, at(), preview, place.plan()) is True
    assert (later.sends, deletions(place)) == ([], DELETED)
    assert capsys.readouterr().err.count(f"{NEVER}9") == 1
