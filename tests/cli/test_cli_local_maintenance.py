#!/usr/bin/env python3
# Run backup-state against real disposable state with make pytest.
"""Only state_dir is read, destinations are exact and nothing is overwritten."""

from typing import TYPE_CHECKING

import pytest
from cli_local_maintenance_support import Operator
from installation_support import install

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.migration_source import preview_source

if TYPE_CHECKING:
    from pathlib import Path

SLOT = "0000000000000001"
# The installed pin file has no local record, so capture must say so.
WARNING = (
    f"Warning: pin discrepancy in slot {SLOT}: unrecorded_file; "
    "kept in the backup as found, not trusted.\n"
)


@pytest.fixture
def operator(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Operator:
    return Operator(tmp_path, capsys)


def test_backup_prints_generated_and_chosen_destinations_and_warns(
    operator: Operator,
) -> None:
    install(operator.state)
    before = preview_source(operator.state, capture)
    code, out, err = operator.backup()
    [generated] = (operator.state / "backups").iterdir()
    assert (code, out, err) == (0, f"Backup created: {generated}\n", WARNING)
    chosen = operator.folder / "chosen"
    code, out, err = operator.backup("--to", str(chosen))
    assert (code, out, err) == (0, f"Backup created: {chosen}\n", WARNING)
    assert (chosen / "manifest.json").is_file()
    assert (chosen / "known-hosts" / SLOT).read_bytes() == b"first"
    assert list((operator.state / "backups").iterdir()) == [generated]
    assert preview_source(operator.state, capture) == before


def test_backup_never_overwrites_or_initialises(operator: Operator) -> None:
    code, out, err = operator.backup()
    assert (code, out) == (1, "")
    assert err.startswith("Error: ")
    assert not operator.state.exists()
    install(operator.state)
    occupied = operator.folder / "occupied"
    occupied.write_text("keep")
    code, out, err = operator.backup("--to", str(occupied))
    assert (code, out) == (1, "")
    assert err.startswith("Error: ")
    assert occupied.read_text() == "keep"


def test_an_unfilled_state_dir_is_refused_by_name(operator: Operator) -> None:
    code, out, err = operator.backup(state_dir="CHANGE_ME")
    assert (code, out) == (1, "")
    assert "state_dir" in err
