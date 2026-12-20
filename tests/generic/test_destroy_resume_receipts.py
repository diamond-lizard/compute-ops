#!/usr/bin/env python3
# Check resume calls a deletion refused only on a recorded refusal receipt.
"""A provider exception alone is unknown; a refused receipt makes it a refusal."""

from typing import TYPE_CHECKING

from destroy_ledger import deletions, try_outcomes
from destroy_resume_support import KindPort, strand
from port_support import at

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Resolved, Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.destroy_resume_results import Result


def resume_with(place: Site, port: KindPort) -> tuple[Result, ...]:
    """Resume with LookupError declared as this provider's expected failure."""
    resolved = Resolved(port, place.bound.account, (LookupError,))
    with writer(place.access.root) as owner:
        found = {"vast": resolved}
        return resume_interrupted(owner, place.access, found.get, place.naps)


def test_a_provider_exception_from_a_send_is_unknown_and_the_next_target_finishes(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at("9"))
    strand(place, at("10"))
    port = KindPort([Presence.LIVE], [LookupError("lost"), Sent(Reply.DELETED)])
    unknown, finished = resume_with(place, port)
    assert (unknown.status, finished.status) == (Status.UNKNOWN, Status.DELETED)
    assert "lost" in unknown.detail
    assert "in_flight" in try_outcomes(place)
    assert sorted(deletions(place)) == [
        ("instance", "10", "deleted"),
        ("instance", "9", "pending"),
    ]


def test_a_recorded_refusal_counts_even_with_a_raw_provider_exception(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at())
    port = KindPort([Presence.LIVE], [Sent(Reply.REFUSED, LookupError("busy"))])
    (done,) = resume_with(place, port)
    assert done.status is Status.REFUSED
    assert "busy" in done.detail
    assert try_outcomes(place) == ("uncertain", "refused")


def test_an_earlier_refusal_does_not_label_a_later_read_failure(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at(), tries=4)
    refusal = KindPort([Presence.LIVE], [Sent(Reply.REFUSED)])
    (first,) = resume_with(place, refusal)
    assert first.status is Status.REFUSED
    unread: list[Presence | BaseException] = [
        Presence.LIVE,
        LookupError("read failed"),
    ]
    (second,) = resume_with(place, KindPort(unread, [Sent(Reply.UNKNOWN)]))
    assert second.status is Status.UNKNOWN
    assert "read failed" in second.detail
    assert try_outcomes(place) == ("uncertain", "refused", "uncertain")
    assert deletions(place) == (("instance", "9", "pending"),)
