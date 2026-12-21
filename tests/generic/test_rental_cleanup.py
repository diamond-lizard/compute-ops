#!/usr/bin/env python3
# Check ordered failed-rental cleanup against real state, with make pytest.
"""Only recorded targets are sent, each volume try after a fresh label negative."""

from typing import TYPE_CHECKING

from create_attempt_support import Lookup, exact
from destroy_resume_support import KindPort
from rental_recovery_support import drive, failed, original, tries

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

LIVE: list[Presence | BaseException] = [Presence.LIVE]


def test_an_original_negative_deletes_only_the_fresh_volume(
    installed_bound: Bound,
) -> None:
    port, lookup = KindPort(LIVE, [Sent(Reply.DELETED)]), Lookup([CompleteNegative()])
    with failed(installed_bound) as run:
        sent = run.attempt.attempt_id
        result, naps = drive(run, installed_bound, lookup, port, original(run))
        assert not run.grant.spend(sent)
    assert port.sends == [("volume", "11")]
    assert [r.status for r in result.results] == [Status.DELETED]
    assert (result.final_negative, result.lock_held, naps) == (True, True, [])
    assert [t[2] for t in tries(installed_bound)] == ["deleted"]


def test_a_late_instance_is_cleaned_up_before_the_volume(
    installed_bound: Bound,
) -> None:
    port = KindPort(LIVE, [Sent(Reply.DELETED), Sent(Reply.DELETED)])
    lookup = Lookup([exact("4242")])
    with failed(installed_bound) as run:
        result, _ = drive(run, installed_bound, lookup, port, original(run))
    assert port.sends == [("instance", "4242"), ("volume", "11")]
    assert [a.identity.native_id for a in result.adopted] == ["4242"]
    assert [r.status for r in result.results] == [Status.DELETED] * 2
    assert not result.final_negative
    assert len(lookup.calls) == 1


def test_an_occupied_volume_spends_only_its_budget_and_names_the_reason(
    installed_bound: Bound,
) -> None:
    port = KindPort(LIVE, [Sent(Reply.IN_USE)] * 3)
    lookup = Lookup([CompleteNegative()])
    with failed(installed_bound) as run:
        result, naps = drive(run, installed_bound, lookup, port, original(run))
    assert port.sends == [("volume", "11")] * 3
    assert naps == [30, 30]
    assert len(lookup.calls) == 5
    (volume,) = result.surviving
    assert volume.status is Status.EXHAUSTED
    assert "in_use" in volume.detail
    assert not result.final_negative


def test_an_unreadable_volume_sends_nothing_and_charges_nothing(
    installed_bound: Bound,
) -> None:
    port, lookup = KindPort([Presence.UNKNOWN]), Lookup([CompleteNegative()])
    with failed(installed_bound) as run:
        result, _ = drive(run, installed_bound, lookup, port, original(run))
    assert port.sends == []
    assert tries(installed_bound) == []
    assert [r.status for r in result.results] == [Status.UNKNOWN]
    assert not result.final_negative


def test_a_refused_volume_still_gets_its_final_label_check(
    installed_bound: Bound,
) -> None:
    port = KindPort(LIVE, [Sent(Reply.REFUSED), Sent(Reply.DELETED)])
    lookup = Lookup([CompleteNegative(), CompleteNegative(), exact("4242")])
    with failed(installed_bound) as run:
        result, _ = drive(run, installed_bound, lookup, port, original(run))
    assert port.sends == [("volume", "11"), ("instance", "4242")]
    assert [a.identity.native_id for a in result.adopted] == ["4242"]
    assert [r.status for r in result.results] == [Status.DELETED, Status.REFUSED]
    assert not result.final_negative
