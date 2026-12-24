#!/usr/bin/env python3
# Check that nothing a provider reports settles an instance it never showed.
"""Real state and the real destroy path; only the provider port is scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_resume_support import KindPort, resume
from destroy_support import site
from port_script_support import Before
from port_support import at
from shown_support import shown
from sighting_support import unseen

from compute_ops.core.deletion_port import PresenceUnknownError, Sent
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.destroy_preview import DestructionPreview

GOAL, SEND = at("9"), ("instance", "9")
ACK, MISSED, LOST = Sent(Reply.DELETED), Sent(Reply.NOT_FOUND), Sent(Reply.UNKNOWN)


def hidden(tmp_path: Path) -> tuple[Site, DestructionPreview]:
    """Record an unseen instance and the preview shown while it is not listed."""
    place = site(tmp_path)
    instance(place, unseen=True)
    return place, replace(shown(place), unlisted=True)


@pytest.mark.parametrize(
    ("replies", "sends", "acknowledged"),
    [
        ([ACK], 1, True),
        ([MISSED, MISSED], 2, False),
        ([LOST, MISSED], 2, False),
        ([MISSED, ACK], 2, True),
    ],
)
def test_no_reply_and_absent_listing_settle_it(
    tmp_path: Path, replies: list[Sent], sends: int, *, acknowledged: bool
) -> None:
    place, preview = hidden(tmp_path)
    port = KindPort([Presence.ABSENT], list(replies))
    with pytest.raises(UnseenPendingError) as raised:
        destroy(port, place.access, GOAL, preview, place.plan(2, 5))
    assert raised.value.acknowledged is acknowledged
    assert port.sends == [SEND] * sends
    assert place.naps.waits == [5] * (sends - 1)
    assert (unseen(place.access.root), recorded(place)) == (["9"], (SEND,))
    assert deletions(place) == (("instance", "9", "exhausted"),)


def test_an_unknown_presence_sends_nothing(tmp_path: Path) -> None:
    place, preview = hidden(tmp_path)
    port = KindPort([Presence.ABSENT, Presence.UNKNOWN])
    with pytest.raises(PresenceUnknownError):
        destroy(port, place.access, GOAL, preview, place.plan())
    assert (port.sends, deletions(place)) == ([], ())


def test_an_observed_absence_is_refused_by_the_state(tmp_path: Path) -> None:
    place, _ = hidden(tmp_path)
    gone = TargetCheck(GOAL.identity, GOAL.kind, Presence.ABSENT)
    with writer(place.access.root) as owner:
        stamp = local_evidence(owner.root).observed
        choice = Decision(stamp, place.bound.account, 5)
        with pytest.raises(StateError, match="never shown"):
            settle(owner, choice, Absence(gone))
    assert unseen(place.access.root) == ["9"]


def test_an_interrupted_delete_is_resumed_and_stays_pending(tmp_path: Path) -> None:
    place, preview = hidden(tmp_path)
    crash = KindPort([Presence.ABSENT], [Before(RuntimeError("killed"))])
    with pytest.raises(RuntimeError, match="killed"):
        destroy(crash, place.access, GOAL, preview, place.plan(3, 5))
    port = KindPort([Presence.ABSENT], [ACK])
    (done,) = resume(place, port)
    assert (done.status, done.settled) == (Status.UNSEEN, False)
    assert (port.sends, unseen(place.access.root)) == ([SEND], ["9"])
