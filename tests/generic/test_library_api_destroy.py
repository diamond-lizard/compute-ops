#!/usr/bin/env python3
# Check the supported destroy call and its running-work warning on real state.
"""Only the wire and the person are scripted; the preview and guards are real."""

import io
from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, GONE, LIVE, deletes
from destroy_ledger import deletions, recorded
from destroy_records import instance
from fake_terminal import FakeTerminal
from fake_transport import ok
from library_api_support import answering, session_at

from compute_ops import Confirmation, ResourceId, ResourceKind
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy, destroy
from compute_ops.types import (
    DestructionDeclinedError,
    PresenceUnknownError,
    StateError,
    Target,
    TargetGoneError,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

NINE = Target(ResourceId("vast", "9"), ResourceKind.INSTANCE)
ANOTHER = ok('{"instances": {"id": 10, "ssh_host": "proxy", "ssh_port": 100}}')
UNIDENTIFIED = ok('{"instances": {"ssh_host": "proxy", "ssh_port": 100}}')


def watching(seen: list[ResourceId]) -> DestroyPolicy:
    def work(ref: ResourceId) -> tuple[str, ...]:
        seen.append(ref)
        return ("batch-7",)

    return DestroyPolicy(DeleteBudget(2, 5), work, lambda _: None)


def test_a_declined_destroy_shows_the_running_work_and_changes_nothing(
    installed_site: Site,
) -> None:
    instance(installed_site)
    session, _ = session_at(installed_site, LIVE)
    shown = io.StringIO()
    said_no = Confirmation(
        ask=lambda _: "no", output=shown, input_stream=FakeTerminal()
    )
    seen: list[ResourceId] = []
    with pytest.raises(DestructionDeclinedError):
        destroy(session, NINE, said_no, watching(seen))
    assert seen == [NINE.identity]
    assert "Work that may be interrupted: batch-7" in shown.getvalue()
    assert "vast:9" in shown.getvalue()
    assert deletions(installed_site) == ()
    assert recorded(installed_site) == (("instance", "9"),)


def test_an_agreed_destroy_sends_one_delete(installed_site: Site) -> None:
    instance(installed_site)
    session, wire = session_at(installed_site, LIVE, LIVE, DELETED, EMPTY)
    destroy(session, NINE, answering("yes"), watching([]))
    assert deletes(wire.requests) == ["/api/v0/instances/9/"]
    assert [r.method for r in wire.requests] == ["GET", "GET", "DELETE", "GET"]
    assert recorded(installed_site) == ()


@pytest.mark.parametrize(
    ("answer", "refusal"),
    [
        (ANOTHER, PresenceUnknownError),
        (UNIDENTIFIED, PresenceUnknownError),
        (GONE, TargetGoneError),
    ],
)
def test_nothing_is_derived_from_a_record_for_another_instance(
    installed_site: Site, answer: Answer, refusal: type[Exception]
) -> None:
    session, wire = session_at(installed_site, answer, LIVE)
    seen: list[ResourceId] = []
    with pytest.raises(refusal):
        destroy(session, NINE, answering("yes"), watching(seen))
    assert seen == []
    assert len(wire.requests) == 1


def test_another_providers_target_is_refused_before_any_request(
    installed_site: Site,
) -> None:
    session, wire = session_at(installed_site)
    foreign = Target(ResourceId("other", "9"), ResourceKind.INSTANCE)
    with pytest.raises(StateError, match="provider"):
        destroy(session, foreign, answering("yes"), watching([]))
    assert wire.requests == []
