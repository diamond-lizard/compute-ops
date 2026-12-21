#!/usr/bin/env python3
# Check reports work beside a real writer, change nothing and explain local failures.
"""Reports never take the writer lock, repair, checkpoint or fall back to writing."""

import os
import stat
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from checked_support import kept_pin
from common_render_support import decoded
from common_report_support import report_of
from common_ssh_report_support import info
from held_writer import held_by_child
from report_inventory_rows import batch
from report_inventory_support import Script
from report_support import tree_state
from retrieval_support import KEY_PATH
from state_support import ACCOUNT, SECOND
from wal_pending import leave_wal
from wal_support import committed, sidecar

from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.core.reports.report_types import Report


def report_on(held: Pinned) -> Report:
    row = replace(info(held.identity), label=held.instance.target.label)
    script = Script("vast", held.bound.account, batch(row))
    setup = ConnectionSetup(KEY_PATH, held.lookup.reader)
    return report_of(held.bound.root, script, connections=setup)


def kept_with_log(parent: Path) -> Pinned:
    """Pin an instance in the real record format, then leave an uncheckpointed log."""
    held = kept_pin(parent, carried=False)
    leave_wal(held.bound.root, held.bound.account)
    assert sidecar(held.bound.root, "-wal").stat().st_size > 0
    return held


def test_status_renders_while_another_process_holds_the_writer(tmp_path: Path) -> None:
    held = kept_with_log(tmp_path)
    before = (tree_state(held.bound.root), local_evidence(held.bound.root))
    with held_by_child(held.bound.root):
        (row,) = decoded(report_on(held))["resources"]
    assert isinstance(row["reach"], str)
    assert "StrictHostKeyChecking=yes" in row["reach"]
    assert (tree_state(held.bound.root), local_evidence(held.bound.root)) == before


def test_reports_leave_records_revisions_and_managed_files_unchanged(
    tmp_path: Path,
) -> None:
    held = kept_with_log(tmp_path)
    before = (tree_state(held.bound.root), local_evidence(held.bound.root))
    report_on(held)
    report_of(held.bound.root, Script("vast", held.bound.account, batch()))
    assert (tree_state(held.bound.root), local_evidence(held.bound.root)) == before


@contextmanager
def unreadable(path: Path) -> Iterator[None]:
    """Remove all access to one file, proving the denial is real, then restore."""
    original = stat.S_IMODE(path.stat().st_mode)
    path.chmod(0)
    try:
        assert not os.access(path, os.R_OK), "Run storage checks unprivileged"
        yield
    finally:
        path.chmod(original)


@pytest.mark.parametrize("suffix", ["-wal", "-shm", ""])
def test_an_unreadable_database_file_explains_itself_and_changes_nothing(
    tmp_path: Path, suffix: str
) -> None:
    root = tmp_path / "state"
    committed(root)
    scripts = (Script("vast", ACCOUNT, batch()), Script("another", SECOND, batch()))
    before = tree_state(root)
    refused = pytest.raises(StateError, match="restore owner access")
    with unreadable(sidecar(root, suffix)), refused:
        report_of(root, *scripts)
    assert [script.calls for script in scripts] == [[], []]
    assert tree_state(root) == before
    found = report_of(root, *scripts)
    assert (found.issues, found.provider_errors, found.reconcile_exit) == ((), (), 0)
