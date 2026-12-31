#!/usr/bin/env python3
# Check status and reconcile report each set of contradicting records once.
"""Real state and commands; only the wire and the owner are fakes."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_damaged_identity_support import label_of
from cli_forced_forget_damage import all_three, wrong_attempt, wrong_key, wrong_record
from cli_report_support import Machine
from cli_report_wire import Listings
from destroy_records import instance
from destroy_support import site

from compute_ops.core.reports.report_types import ISSUES_EXIT

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from click.testing import Result

FORCE = "'compute-ops forget --instance {} --force'"
SHAPES = [
    pytest.param(wrong_record, ("8", "9", "9"), id="wrong record"),
    pytest.param(wrong_key, ("9", "8", "9"), id="wrong key"),
    pytest.param(wrong_attempt, ("9", "9", "8"), id="wrong attempt"),
    pytest.param(all_three, ("7", "8", "9"), id="all three"),
]


def contradictions(said: Result) -> list[dict[str, object]]:
    """Return the contradiction issues of one JSON report."""
    issues = json.loads(said.stdout)["issues"]
    return [item for item in issues if item["type"] == "contradictory_records"]


@pytest.mark.parametrize("listed", [True, False])
@pytest.mark.parametrize("command", ["status", "reconcile"])
@pytest.mark.parametrize(("breaker", "natives"), SHAPES)
def test_each_damage_is_reported_once_with_every_id(
    tmp_path: Path,
    breaker: Callable[[Path], None],
    natives: tuple[str, str, str],
    command: str,
    *,
    listed: bool,
) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root, proof, label = place.access.root, place.bound.account, label_of(place)
    rows = [{"id": 9, "label": label}] if listed else []
    machine = Machine(tmp_path, root, proof, Listings(rows=rows))
    before = machine.run(command, machine.config()).exit_code
    status = command == "status"
    # The rental is unfinished, so ``reconcile`` has an issue before the damage.
    assert before == (0 if status else ISSUES_EXIT)
    after = 0 if status else ISSUES_EXIT
    breaker(root)
    text = machine.run(command, machine.config())
    structured = machine.run(command, machine.config(), "--json")
    assert (text.exit_code, structured.exit_code) == (after, after)
    (issue,) = contradictions(structured)
    assert (issue["command"], issue["label"]) == (None, label)
    record, key, made = natives
    force = FORCE.format(issue["qualified_id"])
    found = (
        f"instance record vast:{record} (label {label})",
        f"host-key record vast:{key}",
        f"rental attempt vast:{made} (label {label})",
        force,
    )
    assert text.stdout.count("**contradictory_records**") == 1
    for part in found:
        assert part in str(issue["action"])
        assert part in text.stdout
