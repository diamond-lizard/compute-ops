#!/usr/bin/env python3
# Check a later destroy run whose key may not see the never shown instance.
"""Real state, previews and destroy path; only the provider's answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, SEND
from destroy_answers import EMPTY, GONE
from destroy_ledger import deletions
from destroy_resume_support import KindPort
from key_sight_support import LOST, UNSHOWN, previewed, turning
from port_support import at
from sighting_support import unseen
from unseen_deleted_support import unconfirmed

from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_key_which_lost_its_sight_after_the_question_changes_nothing(
    tmp_path: Path,
) -> None:
    place = unconfirmed(tmp_path)
    preview = previewed(place.access, GONE, EMPTY)
    access = turning(place.bound, UNSHOWN)
    port = KindPort([ABSENT])
    with pytest.raises(StateError, match=LOST):
        destroy(port, access, at(), preview, place.plan())
    assert port.sends == []
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert unseen(place.access.root) == ["9"]


def test_a_key_which_may_not_see_it_may_send_again(tmp_path: Path) -> None:
    place = unconfirmed(tmp_path)
    access = turning(place.bound, UNSHOWN)
    preview = previewed(access, GONE)
    assert preview.unlisted
    assert not preview.absent
    port = KindPort([ABSENT], [ACK])
    with pytest.raises(UnseenPendingError):
        destroy(port, access, at(), preview, place.plan())
    assert (port.sends, unseen(place.access.root)) == ([SEND], ["9"])
