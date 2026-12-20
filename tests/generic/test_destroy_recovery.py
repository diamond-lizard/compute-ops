#!/usr/bin/env python3
# Check an explicit destroy during restoration recovery needs an interactive answer.
"""Advance consent is refused; an interactive answer is audited and renewed."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, LIVE, deletes
from destroy_ledger import deletions
from destroy_recovery_support import destroy_interactively, restored_site
from destroy_support import destroy_instance
from fake_transport import ScriptedTransport
from operation_support import decision
from recovery_execution_support import actions, approve
from resource_fixtures import live

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_an_interactive_destroy_succeeds_and_is_audited(tmp_path: Path) -> None:
    place, _ = restored_site(tmp_path)
    destroy_interactively(place, ScriptedTransport([LIVE, DELETED]))
    assert deletions(place) == (("instance", "9", "deleted"),)
    steps = ["authorize", "charge", "outcome", "dispose"]
    assert actions(place.bound.root) == steps


def test_advance_consent_is_refused_before_anything_is_sent(tmp_path: Path) -> None:
    place, _ = restored_site(tmp_path)
    transport = ScriptedTransport([])
    with pytest.raises(StateError, match="omit advance consent"):
        destroy_instance(place, transport)
    assert transport.requests == []
    assert deletions(place) == ()


def test_a_pending_deletion_is_resumed_only_after_its_consent_is_renewed(
    tmp_path: Path,
) -> None:
    place, recorded = restored_site(tmp_path)
    with writer(place.bound.root) as owner:
        approve(owner, live(recorded))
    destroy_interactively(place, ScriptedTransport([LIVE, DELETED]))
    assert deletions(place) == (("instance", "9", "deleted"),)
    steps = ["authorize", "reauthorize", "charge", "outcome", "dispose"]
    assert actions(place.bound.root) == steps


def test_a_try_in_flight_needs_fresh_consent_before_a_second_run_deletes(
    tmp_path: Path,
) -> None:
    place, recorded = restored_site(tmp_path)
    with writer(place.bound.root) as owner:
        intent, target = approve(owner, live(recorded))
        debit(owner, decision(owner, 102), intent, target)
    first = ScriptedTransport([LIVE])
    with pytest.raises(StateError, match="fresh interactive consent"):
        destroy_interactively(place, first)
    assert deletes(first.requests) == []
    second = ScriptedTransport([LIVE, DELETED])
    destroy_interactively(place, second)
    assert deletes(second.requests) == ["/api/v0/instances/9/"]
    assert deletions(place) == (("instance", "9", "deleted"),)
