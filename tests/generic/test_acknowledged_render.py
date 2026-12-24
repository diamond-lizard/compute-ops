#!/usr/bin/env python3
# Check the rendered JSON and Markdown of an acknowledged, unconfirmed delete.
"""Real state and report build; only the listings are scripted, with make pytest."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from handoff_support import exhausted
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import seen_instance
from state_support import ACCOUNT

from compute_ops.core.reports.report_json import render_json
from compute_ops.core.reports.report_markdown import render_markdown
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("state", "types"),
    [
        ("listed", {"destroy_failed", "destroy_uncertain"}),
        ("unreadable", {"destroy_uncertain"}),
        ("absent", {"gone_after_destroy", "destroy_uncertain"}),
    ],
)
def test_rendered_reports_name_the_acknowledgement(
    tmp_path: Path, state: str, types: set[str]
) -> None:
    spent = exhausted(tmp_path, Reply.DELETED, limit=3)
    rows = (seen_instance(spent.identity.native_id),) if state == "listed" else ()
    listing = batch(*rows, complete=state != "unreadable")
    source = Script("vast", ACCOUNT, listing).source()
    report = build_report(tmp_path, (source,), DEFAULT_TOOL_IDENTITY)
    document = json.loads(render_json(report, NOW, DEFAULT_TOOL_IDENTITY))
    found = [i for i in document["issues"] if i["stage"] == "delete_acknowledged"]
    assert {i["type"] for i in found} == types
    assert {i["remaining"] for i in found} == {None}
    text = render_markdown(report, "Status", NOW, DEFAULT_TOOL_IDENTITY)
    assert "stage delete_acknowledged" in text
    assert "tries are exhausted" not in text
    assert "compute-ops forget --instance" not in text
