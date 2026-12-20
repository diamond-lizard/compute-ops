#!/usr/bin/env python3
# Check resumed deletions run instances first, and Vast resume reads fail closed.
"""A volume never goes ahead of a machine, and a failed read is never a refusal."""

from typing import TYPE_CHECKING

import pytest
from destroy_ledger import deletions
from destroy_resume_support import INSTANCE, VOLUME, KindPort, resume, strand
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from port_support import at

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.destroy_resume import ResumePort
from compute_ops.providers.vast.destroy_send import VastDeletionPort
from compute_ops.providers.vast.http_types import NetworkFailureError
from compute_ops.providers.vast.retry_errors import TransientFailurePersistedError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

DELETED = Sent(Reply.DELETED)


def test_instances_go_first_each_kind_in_its_original_order(
    installed_site: Site,
) -> None:
    place = installed_site
    for goal in (at("11", VOLUME), at("10"), at("9")):
        strand(place, goal)
    port = KindPort([Presence.LIVE], [DELETED] * 3)
    done = resume(place, port)
    expected = [("instance", "10"), ("instance", "9"), ("volume", "11")]
    assert port.sends == expected
    assert [
        (item.target.kind.value, item.target.identity.native_id) for item in done
    ] == expected
    assert {item.status for item in done} == {Status.DELETED}


def test_a_refused_instance_keeps_its_budget_and_a_later_pass_finishes_it(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at("11", VOLUME))
    strand(place, at("9"))
    port = KindPort([Presence.LIVE], [Sent(Reply.REFUSED), DELETED])
    done = resume(place, port)
    assert [(item.target.kind, item.status) for item in done] == [
        (INSTANCE, Status.REFUSED),
        (VOLUME, Status.DELETED),
    ]
    assert sorted(deletions(place)) == [
        ("instance", "9", "pending"),
        ("volume", "11", "deleted"),
    ]
    (again,) = resume(place, KindPort([Presence.LIVE], [DELETED]))
    assert again.status is Status.DELETED


def test_a_failed_vast_read_is_unknown_to_resume_but_raises_in_the_plain_port() -> None:
    failed = NetworkFailureError("GET", "/api/v0/instances/9/", "timed out")
    answers = [failed, failed, failed]
    resuming = ResumePort(VastDeletionPort(scripted_client(ScriptedTransport(answers))))
    assert resuming.observe(at()) is Presence.UNKNOWN
    plain = VastDeletionPort(scripted_client(ScriptedTransport(list(answers))))
    with pytest.raises(TransientFailurePersistedError):
        plain.observe(at())
