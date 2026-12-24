#!/usr/bin/env python3
# Check an interrupted explicit deletion resumes on its original budget alone.
"""Completion, stale absence and equal numeric IDs, on real state and a neutral port."""

from typing import TYPE_CHECKING

from destroy_ledger import deletions, recorded, try_outcomes, try_replies
from destroy_records import pinned_instance
from destroy_resume_support import INSTANCE, VOLUME, KindPort, resume, strand
from pin_support import slot_file
from port_support import at

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_a_live_target_finishes_within_its_original_budget_and_wait(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at(), tries=3)
    lost = Sent(Reply.UNKNOWN)
    port = KindPort([Presence.LIVE], [lost, Sent(Reply.DELETED)])
    (done,) = resume(place, port)
    assert done.status is Status.DELETED
    assert place.naps.waits == [7.0, 7.0]
    assert try_outcomes(place) == ("uncertain", "uncertain", "uncertain")
    assert try_replies(place) == ("interrupted", "unknown", "deleted")
    assert deletions(place) == (("instance", "9", "deleted"),)
    looks = ["inventory", "send", "look", "send", "inventory"]
    assert [call[0] for call in port.calls] == looks


def test_an_absent_target_is_settled_as_stale_and_keeps_its_record_and_pin(
    installed_site: Site,
) -> None:
    place = installed_site
    pinned_instance(place)
    strand(place, at(), record=False)
    port = KindPort([Presence.ABSENT])
    (done,) = resume(place, port)
    assert done.status is Status.GONE
    assert "compute-ops forget --instance vast:9" in done.detail
    assert (port.sends, deletions(place)) == ([], (("instance", "9", "gone"),))
    assert recorded(place) == (("instance", "9"),)
    assert slot_file(place.bound.root).exists()


def test_equal_ids_of_two_kinds_are_resumed_separately_instance_first(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at("7", VOLUME))
    strand(place, at("7", INSTANCE))
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)] * 2)
    done = resume(place, port)
    assert [(item.target.kind, item.status) for item in done] == [
        (INSTANCE, Status.DELETED),
        (VOLUME, Status.DELETED),
    ]
    assert port.sends == [("instance", "7"), ("volume", "7")]
    assert sorted(deletions(place)) == [
        ("instance", "7", "deleted"),
        ("volume", "7", "deleted"),
    ]
    assert recorded(place) == ()


def test_a_deleted_instance_has_its_pending_pin_disposal_finished(
    installed_site: Site,
) -> None:
    place = installed_site
    pinned_instance(place)
    strand(place, at(), record=False)
    (done,) = resume(place, KindPort([Presence.LIVE], [Sent(Reply.DELETED)]))
    assert done.status is Status.DELETED
    assert not slot_file(place.bound.root).exists()
    assert recorded(place) == ()
