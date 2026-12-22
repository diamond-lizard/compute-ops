#!/usr/bin/env python3
# Build, render and slice reports so recovery tests read one fact at a time.
"""Reports are built over real roots; rendering uses the fixed test clock."""

from typing import TYPE_CHECKING, Any

from common_render_support import decoded, render
from common_report_support import report_of
from report_support import tree_state
from retrieval_support import KEY_PATH

from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.reports.report_recovery_types import RecoveryReport
from compute_ops.core.state.report_recovery import PinState
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from report_inventory_support import Script

    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.state.pin_files import Reader


def build(root: Path, script: Script, reader: Reader | None = None) -> RecoveryReport:
    """Build one report; with a ``reader`` pins are judged for connection data."""
    setup = None if reader is None else ConnectionSetup(KEY_PATH, reader)
    found = report_of(root, script, connections=setup)
    assert isinstance(found, RecoveryReport)
    return found


def document(found: RecoveryReport) -> dict[str, Any]:
    """Return the whole JSON report."""
    return decoded(found)


def row_of(found: RecoveryReport) -> dict[str, Any]:
    """Return the JSON of the report's one resource row."""
    (row,) = document(found)["resources"]
    return row  # type: ignore[no-any-return]


def markdown(found: RecoveryReport) -> str:
    """Render the report as markdown."""
    return render(found, as_json=False).text


def part(text: str, title: str) -> str:
    """Return the markdown section starting with ``title``, or an empty string."""
    for block in text.split("\n## "):
        if block.startswith(title.removeprefix("## ")):
            return block
    return ""


def untouched(root: Path) -> tuple[dict[str, str], object]:
    """Fingerprint every managed file and the recorded local evidence."""
    return tree_state(root), local_evidence(root)


def refused(
    found: ReportConnection | None, state: PinState = PinState.CONFLICT
) -> ReportConnection:
    """Assert the evidence is diagnosed ``state`` and gives no path, command or hint.

    Only a missing pin is ever offered a first record command.
    """
    assert found is not None
    assert not found.host_key_recorded
    assert found.known_hosts is None
    assert (found.options, found.reach, found.record_command) == (None, None, None)
    assert found.pin is not None
    assert found.pin.state is state
    return found
