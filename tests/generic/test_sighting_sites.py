#!/usr/bin/env python3
# Check which provider reads after a create are recorded as a sighting.
"""Real state and locks; only the provider and ssh answers are scripted."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_support import FakePort
from create_attempt_support import Lookup, exact
from creation_support import started
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_records import instance, pinned_instance
from destroy_recovery_support import restore
from destroy_resume_support import KindPort
from destroy_support import destroy_instance, site
from fake_transport import ScriptedTransport
from rental_recovery_support import drive, failed, original
from sighting_support import seen_ids

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_recovery_by_label_counts(installed_bound: Bound) -> None:
    port, lookup = KindPort([Presence.UNKNOWN]), Lookup([exact("4242")])
    with failed(installed_bound) as rental:
        drive(rental, installed_bound, lookup, port, original(rental))
    assert seen_ids(installed_bound.root) == ["4242"]


def test_automatic_cleanup_records_its_live_read(installed_bound: Bound) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    with started(installed_bound) as rental:
        rental.confirm("4242")
        with rental.step(rental.clock()) as db:
            recover_rental(db, rental.proof, rental.attempt.op_id, 9)
        assert seen_ids(installed_bound.root) == []
        drive(rental, installed_bound, Lookup([CompleteNegative()]), port)
    assert seen_ids(installed_bound.root) == ["4242"]


def test_an_explicit_destroy_records_its_live_read(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    assert seen_ids(place.bound.root) == ["9"]


def test_a_pinned_endpoint_counts(tmp_path: Path) -> None:
    place = site(tmp_path)
    pinned_instance(place)
    assert seen_ids(place.bound.root) == ["9"]


def test_retaining_a_live_match_in_recovery_counts(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    restore(place)
    assert seen_ids(place.bound.root) == []
    port = FakePort({(ResourceKind.INSTANCE, "9"): found.target.label})
    request = named(ResourceKind.INSTANCE, "9")
    run(place, port, request, Operator().confirmation())
    assert seen_ids(place.bound.root) == ["9"]
