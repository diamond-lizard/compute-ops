#!/usr/bin/env python3
# Check pre-spend and post-response pin conflicts with make pytest.
"""No provider calls; isolated pin inventories model changes between checks."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, identified, prepared
from name_support import checked
from state_support import ACCOUNT, new_id, observed, staged

from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.pin_slots import PinSlotError, inspect_pins, slot_name
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.retry import retry_wait
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_occupied_path_blocks_even_the_first_volume_charge(
    tmp_path: Path, policy: Rental, quote: Quote
) -> None:
    path, owner, first = staged(tmp_path)
    directory = tmp_path / "known-hosts"
    directory.mkdir()
    existing = directory / slot_name(1)
    existing.write_bytes(b"unclassified")
    request = CreateRequest(quote, inspect_pins(tmp_path), checked())
    with (
        pytest.raises(PinSlotError, match="occupied"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, policy, request, 1)
    assert observed(path) == first
    assert existing.read_bytes() == b"unclassified"


def test_recheck_before_rate_limit_retry(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    directory = tmp_path / "known-hosts"
    directory.mkdir()
    request = CreateRequest(INSTANCE, inspect_pins(tmp_path), checked())
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, POLICY, request, 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        window = reject(db, ACCOUNT, old.attempt_id, Rejection.RATE_LIMIT, 2)
    assert window is not None
    (directory / slot_name(1)).touch()
    updated = replace(request, pins=inspect_pins(tmp_path), name=checked())
    current = observed(path)
    with (
        pytest.raises(PinSlotError, match="occupied"),
        change(path, owner, current, ACCOUNT) as db,
    ):
        retry_wait(db, ACCOUNT, old.attempt_id, (window, updated), 3)
    assert observed(path) == current
    with snapshot(path) as db:
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (1,)


def test_post_dispatch_conflict_preserves_only_a_candidate(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    (tmp_path / "known-hosts").mkdir()
    (tmp_path / "known-hosts" / slot_name(1)).touch()
    result = identified(sent, "0001", 2)
    observation = replace(result.observation, pins=inspect_pins(tmp_path))
    conflict = replace(result, observation=observation)
    with pytest.raises(PinSlotError, match="occupied"):
        record_result(path, owner, observed(path), ACCOUNT, conflict)
    with snapshot(path) as db:
        stored = read_attempt(db, sent.attempt_id)
        assert stored.status is AttemptStatus.UNCLEAR
        assert stored.candidate_id == "0001"
        assert stored.result_id is None
        assert unresolved(db) == (sent.attempt_id,)
        assert db.execute("SELECT * FROM resource").fetchall() == []
    wrong = identified(sent, "1", 3)
    with pytest.raises(StateError, match="conflicts"):
        record_result(path, owner, observed(path), ACCOUNT, wrong)


def test_missing_pin_directory_is_not_created_by_preflight(tmp_path: Path) -> None:
    with pytest.raises(PinSlotError, match="known-hosts"):
        inspect_pins(tmp_path)
    assert not (tmp_path / "known-hosts").exists()
