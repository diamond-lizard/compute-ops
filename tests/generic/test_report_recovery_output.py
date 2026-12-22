#!/usr/bin/env python3
# Check restored pins appear as saved endpoints, labelled, in both report formats.
"""The command uses the saved address only; the live assignment is just a label."""

import shlex
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from common_ssh_report_support import ENDPOINT
from pin_support import slot_file
from recovery_report_support import carried_pin, listing, live
from report_recovery_support import build, document, markdown, part, row_of

if TYPE_CHECKING:
    from pathlib import Path


def test_a_matching_restored_pin_is_a_saved_endpoint_not_ordinary_reach(
    tmp_path: Path,
) -> None:
    held = carried_pin(tmp_path)
    script = listing(held.bound.account, (live(held.instance.target.label),))
    report = build(held.bound.root, script, held.lookup.reader)
    row = row_of(report)
    saved = row["saved_endpoint"]
    assert (saved["host"], saved["port"], saved["user"]) == ("proxy", 100, "root")
    assert (saved["assignment"], saved["live_endpoint"]) == ("matches", None)
    assert (saved["fingerprint"], saved["source"]) == ("SHA256:first", "bootstrap")
    words = shlex.split(saved["reach"])
    assert f"UserKnownHostsFile={slot_file(held.bound.root)}" in words
    assert {"StrictHostKeyChecking=yes", "Port=100"} <= set(words)
    assert words[-1] == "root@proxy"
    ssh = row["ssh"]
    assert (row["reach"], ssh["known_hosts"], ssh["host_key_recorded"]) == (
        None,
        None,
        False,
    )
    text = markdown(report)
    assert saved["reach"] in part(text, "Saved endpoints")
    assert "(live assignment matches)" in text
    assert "## Reach" not in text


@pytest.mark.parametrize("assignment", ["changed", "unverified"])
def test_a_changed_or_unverified_assignment_is_labelled_never_adopted(
    tmp_path: Path, assignment: str
) -> None:
    held = carried_pin(tmp_path)
    moved = None if assignment == "unverified" else replace(ENDPOINT, host="elsewhere")
    row = live(held.instance.target.label, moved)
    script = listing(held.bound.account, (row,))
    report = build(held.bound.root, script, held.lookup.reader)
    shown = row_of(report)
    saved = shown["saved_endpoint"]
    assert (saved["host"], saved["port"], saved["assignment"]) == (
        "proxy",
        100,
        assignment,
    )
    assert shown["reach"] is None
    if assignment == "changed":
        assert saved["live_endpoint"] == "elsewhere:100"
        assert shlex.split(saved["reach"])[-1] == "root@proxy"
        assert "elsewhere" not in saved["reach"]
        assert shown["ssh"]["record_command"] is None
    else:
        assert (saved["user"], saved["reach"], shown["ssh"]) == (None, None, None)
        assert "login user is not established" in markdown(report)
    assert document(report)["recovery"]["active"] is True
