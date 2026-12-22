#!/usr/bin/env python3
# Check an active recovery leads both reports and changes no exit or state.
"""Recovery is shown prominently; inventory and issue exits keep their meaning."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from checked_support import kept_pin
from common_report_support import OURS, broken, seen
from recovery_report_support import carried_pin, listing, live
from report_inventory_rows import batch
from report_inventory_support import Script
from report_recovery_support import build, document, markdown, part, untouched

from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from pathlib import Path

RESUME = "compute-ops restore-state --resume"


def test_recovery_leads_both_formats_with_the_snapshot_and_the_way_out(
    tmp_path: Path,
) -> None:
    held = carried_pin(tmp_path)
    root, account = held.bound.root, held.bound.account
    recovery = observe(root).recovery
    assert recovery is not None
    found = build(root, listing(account, (live(held.instance.target.label),)))
    shown = document(found)["recovery"]
    assert shown["active"] is True
    assert shown["snapshot_id"] == recovery.snapshot_id
    assert shown["installed_at"] == recovery.installed_at
    assert shown["resume_command"] == {"argv": RESUME.split(), "shell": RESUME}
    text = markdown(found)
    assert text.index("Restoration recovery is active") < text.index("## Resources")
    block = part(text, "Restoration recovery is active")
    assert recovery.snapshot_id in block
    assert RESUME in block
    assert "does not lift this" in block


def test_an_ordinary_installation_shows_no_recovery(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    script = listing(held.bound.account, (live(held.instance.target.label),))
    found = build(held.bound.root, script)
    assert document(found)["recovery"] is None
    assert document(found)["recovery_resolutions"] == []
    assert "recovery" not in markdown(found).lower()


def test_recovery_keeps_the_inventory_and_issue_exits(tmp_path: Path) -> None:
    held = carried_pin(tmp_path)
    root, account = held.bound.root, held.bound.account
    label = held.instance.target.label
    clean = build(root, listing(account, (live(label),)))
    assert (clean.status_exit, clean.reconcile_exit) == (0, 0)
    stray = replace(seen("10", OURS), endpoint=None)
    issued = build(root, listing(account, (live(label), stray)))
    assert (issued.status_exit, issued.reconcile_exit) == (0, 4)
    failed = Script("vast", account, broken())
    gap = build(root, failed)
    assert (gap.status_exit, gap.reconcile_exit) == (3, 3)
    assert document(gap)["recovery"]["active"] is True


@pytest.mark.parametrize("connected", [False, True])
def test_a_report_during_recovery_changes_nothing(
    tmp_path: Path, *, connected: bool
) -> None:
    held = carried_pin(tmp_path)
    root = held.bound.root
    before = untouched(root)
    reader = held.lookup.reader if connected else None
    row = live(held.instance.target.label)
    build(root, listing(held.bound.account, (row,)), reader)
    build(root, Script("vast", held.bound.account, batch()))
    assert untouched(root) == before
