"""A built report links a pin to a row only while the ordinary pin proves current."""

import shlex
from dataclasses import replace
from typing import TYPE_CHECKING

from checked_support import kept_pin
from common_report_support import report_of, seen
from common_ssh_report_support import ENDPOINT
from pin_support import slot_file
from report_inventory_rows import batch
from report_inventory_support import Script
from retrieval_support import KEY_PATH

from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.reports.report_types import Report


def build(held: Pinned) -> Report:
    """Report the pinned instance at its saved endpoint, proven by its own account."""
    row = replace(seen("9", held.instance.target.label), endpoint=ENDPOINT)
    script = Script("vast", held.bound.account, batch(row))
    setup = ConnectionSetup(KEY_PATH, held.lookup.reader)
    return report_of(held.bound.root, script, connections=setup)


def link_of(report: Report) -> ReportConnection:
    """Return the one row's connection facts."""
    (row,) = report.resources
    assert row.recorded
    assert row.connection is not None
    return row.connection


def test_an_ordinary_pin_gives_the_row_one_strict_reach_command(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    root = held.bound.root
    before = (observe(root).inventory.names, slot_file(root).read_bytes())
    found = link_of(build(held))
    assert found.host_key_recorded
    assert found.known_hosts == slot_file(root)
    words = shlex.split(found.reach or "")
    assert "StrictHostKeyChecking=yes" in words
    assert words[words.index("-i") + 1] == str(KEY_PATH)
    assert (observe(root).inventory.names, slot_file(root).read_bytes()) == before


def test_a_pin_carried_through_a_restore_gives_no_command(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=True)
    found = link_of(build(held))
    assert not found.host_key_recorded
    assert found.known_hosts is None
    assert found.options is None
    assert found.reach is None
    assert found.record_command is not None
