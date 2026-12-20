#!/usr/bin/env python3
# Check the injected reader sees only staged copies, and the stage lifetime.
"""Live or copy changes around the reader never become trust or silent findings."""

from typing import TYPE_CHECKING

import pytest
from backup_pins_assess_support import GOOD, ONE, TWO, assess
from backup_pins_support import guarded, hosts, parent_of, put, settled
from pin_support import fingerprints

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_pins import assess_pins, copy_pins
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_pins import CopiedPins
    from compute_ops.core.state.backup_stage import StagedDirectory


def test_the_reader_sees_only_nonempty_staged_copies(tmp_path: Path) -> None:
    seen: list[Path] = []

    def reader(path: Path) -> tuple[str, ...]:
        seen.append(path)
        assert path.stat().st_mode & 0o777 == 0o600
        return fingerprints(path)

    assess(tmp_path, setup=lambda root: put(root, TWO, b""), reader=reader)
    (path,) = seen
    assert (path.name, path.parent.name) == (ONE, "known-hosts")
    assert path.parent.parent.name.startswith(".backup-stage-")
    assert "state" not in path.parts


def test_a_reader_that_alters_its_copy_is_a_mismatch(tmp_path: Path) -> None:
    def scribble(path: Path) -> tuple[str, ...]:
        path.write_bytes(GOOD + b"more\n")
        return ("SHA256:first",)

    with pytest.raises(SnapshotMismatchError):
        assess(tmp_path, reader=scribble)


def test_live_changes_while_reading_do_not_alter_findings(tmp_path: Path) -> None:
    def reader(path: Path) -> tuple[str, ...]:
        (hosts(tmp_path / "state") / ONE).write_bytes(b"junk\n")
        return fingerprints(path)

    assert assess(tmp_path, reader=reader) == ()


def _copy(root: Path, stage: StagedDirectory) -> CopiedPins:
    with guarded(root) as (tree, db):
        return copy_pins(tree, db, stage)


def _marks(stage: StagedDirectory) -> list[tuple[str, int]]:
    return [(p.name, p.stat().st_mtime_ns) for p in stage.path.rglob("*")]


def test_assessing_needs_an_open_stage_and_never_writes_it(tmp_path: Path) -> None:
    root = tmp_path / "state"
    settled(root)
    put(root, ONE, GOOD)
    with (
        parent_of(tmp_path) as base,
        staged_directory(base, "out", native_filesystem()) as stage,
    ):
        copied = _copy(root, stage)
        before = _marks(stage)
        assert assess_pins(stage, copied, fingerprints) == ()
        assert _marks(stage) == before
        stage.publish()
        with pytest.raises(StateError, match="no longer open"):
            assess_pins(stage, copied, fingerprints)
