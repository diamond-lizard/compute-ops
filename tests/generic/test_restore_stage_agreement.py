#!/usr/bin/env python3
# Require a staged pin to match the recorded key by a local fingerprint reader.
"""An unauthenticated manifest never makes a contradicting file a preserved pin."""

from typing import TYPE_CHECKING

import pytest
from pin_support import never
from restore_stage_fixtures import consistent
from restore_stage_support import destination, stage, stage_dir
from restore_verify_support import make

from vast_engine.state.backup_snapshot_evidence import SnapshotMismatchError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.pin_files import Reader


def _conflicting(_: Path) -> tuple[str, ...]:
    return ("SHA256:something-else",)


def _two(_: Path) -> tuple[str, ...]:
    return ("SHA256:first", "SHA256:second")


def _unreadable(_: Path) -> tuple[str, ...]:
    message = "not a key file"
    raise ValueError(message)


@pytest.mark.parametrize("reader", [_conflicting, _two, _unreadable])
def test_key_contradicting_the_recorded_one_is_never_preserved(
    tmp_path: Path, reader: Reader
) -> None:
    fx = consistent(tmp_path)  # manifest and bytes agree and omit any gap
    with (
        destination(tmp_path) as job,
        pytest.raises(SnapshotMismatchError, match="contradicts"),
    ):
        stage(job, fx, reader=reader)
    assert stage_dir(tmp_path / "dest") == []


def test_reader_sees_exactly_the_staged_copy_of_the_backup_bytes(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    original = (fx.backup / "known-hosts" / fx.slot).read_bytes()
    seen: list[tuple[Path, bytes]] = []

    def reader(path: Path) -> tuple[str, ...]:
        seen.append((path, path.read_bytes()))
        return ("SHA256:first",)

    with destination(tmp_path) as job:
        staged = stage(job, fx, reader=reader)
    folder = tmp_path / "dest" / staged.stage.name / "known-hosts"
    assert seen == [(folder / fx.slot, original)]


def test_reader_never_runs_for_a_pin_the_backup_flags(tmp_path: Path) -> None:
    fx = make(tmp_path)  # unrecorded file: discrepant, so never copied or read
    with destination(tmp_path) as job:
        staged = stage(job, fx, reader=never)
    assert staged.pins == ((fx.slot, "discrepant"),)


def test_staged_pin_changed_while_the_reader_runs_is_refused(tmp_path: Path) -> None:
    fx = consistent(tmp_path)

    def reader(path: Path) -> tuple[str, ...]:
        path.write_bytes(b"key SHA256:first\nextra\n")
        return ("SHA256:first",)

    with (
        destination(tmp_path) as job,
        pytest.raises(SnapshotMismatchError, match="preserved pin set"),
    ):
        stage(job, fx, reader=reader)
    assert stage_dir(tmp_path / "dest") == []
