#!/usr/bin/env python3
# Run a synthetic upgrade through migrate-state with make pytest.
"""An upgrade needs an explicit answer at a terminal and backs up first."""

import io
from typing import TYPE_CHECKING

import pytest
from cli_local_maintenance_support import Operator, Terminal, unasked
from installation_support import install
from migration_source_support import evidence_v2
from migration_workflow_support import recipe

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.installation import installation
from compute_ops.core.state.migration import _migrate
from compute_ops.core.state.migration_source import (
    migration_snapshot,
    preview_source,
)
from compute_ops.core.state.schema import SCHEMA_VERSION

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.maintenance import (
        FingerprintReader,
        MigrationConfirm,
        MigrationResult,
    )


def synthetic(
    root: Path, confirm: MigrationConfirm, reader: FingerprintReader
) -> MigrationResult:
    """Run the real workflow with the synthetic upgrade registered."""
    return _migrate(root, confirm, reader, BackupMedia(), recipe())


@pytest.fixture
def operator(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Operator:
    return Operator(tmp_path, capsys)


@pytest.mark.parametrize(
    ("confirmation", "reason"),
    [
        (Confirmation(ask=unasked, input_stream=io.StringIO()), "not a terminal"),
        (Confirmation(ask=lambda _: "", input_stream=Terminal()), "declined"),
        (Confirmation(ask=lambda _: "no", input_stream=Terminal()), "declined"),
    ],
)
def test_without_consent_nothing_changes(
    operator: Operator, confirmation: Confirmation, reason: str
) -> None:
    install(operator.state)
    before = preview_source(operator.state, capture)
    code, out, err = operator.migrate(confirmation, workflow=synthetic)
    assert (code, out) == (1, "")
    assert reason in err
    assert f"Schema version: {SCHEMA_VERSION} -> {SCHEMA_VERSION + 1}\n" in err
    assert "Verified backup will be created at: " in err
    assert preview_source(operator.state, capture) == before
    assert not (operator.state / "backups").exists()


def test_consent_migrates_and_the_backup_is_where_previewed(
    operator: Operator,
) -> None:
    install(operator.state)
    before = preview_source(operator.state, capture)
    consent = Confirmation(ask=lambda _: "yes", input_stream=Terminal())
    code, out, err = operator.migrate(consent, workflow=synthetic)
    [saved] = (operator.state / "backups").iterdir()
    assert code == 0
    assert f"Verified backup will be created at: {saved}\n" in err
    assert out == f"Migrated state at {operator.state}. Verified backup: {saved}\n"
    # Each reader admits one exact schema and never creates a missing database.
    with (
        installation(operator.state) as tree,
        migration_snapshot(tree, evidence_v2) as upgraded,
    ):
        assert upgraded.db.execute("SELECT note FROM extra").fetchall() == [("one",)]
        assert upgraded.evidence.bindings == before.bindings
        assert upgraded.evidence.stamp.revision == before.stamp.revision + 1
    with migration_snapshot(saved / NAME, capture) as kept:
        assert kept.evidence == before
