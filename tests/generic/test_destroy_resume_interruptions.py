#!/usr/bin/env python3
# Check resuming after a crash before or after a send, and between targets.
"""A consumed try is never refunded, and one target's trouble never hides another."""

from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions, try_outcomes, try_replies
from destroy_resume_support import KindPort, resume, strand
from port_support import at

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

DELETED = Sent(Reply.DELETED)


def test_a_try_lost_after_the_send_is_reconciled_then_recharged_once(
    installed_site: Site,
) -> None:
    place = installed_site
    first = strand(place, at())
    port = KindPort([Presence.LIVE], [DELETED])
    (done,) = resume(place, port)
    assert (first.sends, port.sends) == ([("instance", "9")], [("instance", "9")])
    assert done.status is Status.DELETED
    assert try_outcomes(place) == ("uncertain", "uncertain")
    assert try_replies(place) == ("interrupted", "deleted")


def test_a_try_consumed_before_dispatch_is_never_refunded_or_replayed(
    installed_site: Site,
) -> None:
    place = installed_site
    assert strand(place, at(), tries=1, before=True).sends == []
    port = KindPort([Presence.LIVE], [DELETED])
    (done,) = resume(place, port)
    assert done.status is Status.EXHAUSTED
    assert "compute-ops destroy-instance vast:9" in done.detail
    assert (port.sends, try_outcomes(place)) == ([], ("uncertain",))
    assert deletions(place) == (("instance", "9", "exhausted"),)
    assert resume(place, port) == ()


def test_unknown_evidence_after_a_send_stops_without_another_request(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at())
    port = KindPort([Presence.LIVE, Presence.UNKNOWN], [Sent(Reply.UNKNOWN), DELETED])
    (done,) = resume(place, port)
    assert (done.status, port.sends) == (Status.UNKNOWN, [("instance", "9")])
    assert "1 tries remain" in done.detail
    assert deletions(place) == (("instance", "9", "pending"),)


def test_an_interrupt_between_targets_leaves_the_rest_for_a_later_resume(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at("9"))
    strand(place, at("10"))
    stop = KeyboardInterrupt()
    port = KindPort([Presence.LIVE, Presence.ABSENT, stop], [DELETED])
    with pytest.raises(KeyboardInterrupt):
        resume(place, port)
    assert sorted(deletions(place)) == [
        ("instance", "10", "pending"),
        ("instance", "9", "deleted"),
    ]
    later = KindPort([Presence.LIVE], [DELETED])
    (done,) = resume(place, later)
    assert (done.target.identity.native_id, done.status) == ("10", Status.DELETED)


def test_a_refusal_on_one_target_does_not_stop_the_next(installed_site: Site) -> None:
    place = installed_site
    strand(place, at("9"))
    strand(place, at("10"))
    port = KindPort([Presence.LIVE], [Sent(Reply.REFUSED), DELETED])
    refused, finished = resume(place, port)
    assert (refused.status, finished.status) == (Status.REFUSED, Status.DELETED)
    assert "tries remain" in refused.detail
    assert sorted(deletions(place)) == [
        ("instance", "10", "deleted"),
        ("instance", "9", "pending"),
    ]
