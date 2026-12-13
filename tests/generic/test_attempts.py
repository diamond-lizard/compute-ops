"""Tests for the attempt records that make careful creation possible."""

from pathlib import Path

import pytest

from vast_engine.attempts import (
    UnknownAttemptError,
    begin_attempt,
    new_attempt_id,
    set_attempt_status,
)
from vast_engine.labels import parse_label
from vast_engine.record_store import read_record
from vast_engine.state_records import AttemptRecord, AttemptStatus


def test_an_attempt_starts_out_unconfirmed(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "instance")
    assert attempt.status == AttemptStatus.UNCONFIRMED


def test_an_attempt_is_recorded_before_anything_is_created(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "instance")
    stored = read_record(tmp_path, AttemptRecord, attempt.attempt_id)
    assert stored == attempt


def test_an_attempt_carries_a_label_naming_itself(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "volume")
    assert parse_label(attempt.label) == attempt.attempt_id


def test_attempt_identifiers_do_not_repeat() -> None:
    assert new_attempt_id() != new_attempt_id()


def test_an_attempt_can_be_confirmed(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "instance")
    updated = set_attempt_status(tmp_path, attempt.attempt_id, AttemptStatus.CONFIRMED)
    assert updated.status == AttemptStatus.CONFIRMED
    assert read_record(tmp_path, AttemptRecord, attempt.attempt_id) == updated


def test_an_attempt_can_be_left_unclear(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "instance")
    updated = set_attempt_status(tmp_path, attempt.attempt_id, AttemptStatus.UNCLEAR)
    assert updated.status == AttemptStatus.UNCLEAR


def test_an_attempt_can_be_abandoned(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "volume")
    updated = set_attempt_status(tmp_path, attempt.attempt_id, AttemptStatus.ABANDONED)
    assert updated.status == AttemptStatus.ABANDONED


def test_changing_status_preserves_everything_else(tmp_path: Path) -> None:
    attempt = begin_attempt(tmp_path, "volume")
    updated = set_attempt_status(tmp_path, attempt.attempt_id, AttemptStatus.CONFIRMED)
    assert updated.label == attempt.label
    assert updated.created_at == attempt.created_at
    assert updated.resource_kind == "volume"


def test_an_unknown_attempt_is_reported_as_such(tmp_path: Path) -> None:
    with pytest.raises(UnknownAttemptError, match="nonexistent"):
        set_attempt_status(tmp_path, "nonexistent", AttemptStatus.CONFIRMED)
