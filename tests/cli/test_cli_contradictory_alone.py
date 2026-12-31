#!/usr/bin/env python3
# Check reports of contradictions where nothing else concerns the instances.
"""Real state and commands; only the wire, the owner and operator are fakes."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_identity_support import swap_slots
from cli_damaged_records_support import value
from cli_forced_forget_damage import wrong_key
from cli_forced_forget_support import force, operator
from cli_report_support import Machine
from cli_report_wire import Listings
from destroy_support import site
from resource_fixtures import adopted, destroyed, live
from test_cli_contradictory_reports import contradictions

from compute_ops.core.reports.report_types import ISSUES_EXIT
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def _machine(place: Site, folder: Path, *natives: int) -> Machine:
    """Report over an account which lists these recorded instances."""
    rows: list[dict[str, object]] = []
    for native in natives:
        sql = f"SELECT label FROM resource WHERE native_id = '{native}'"  # noqa: S608
        rows.append({"id": native, "label": value(place.access.root, sql)})
    wire = Listings(rows=rows)
    return Machine(folder, place.access.root, place.bound.account, wire)


@pytest.mark.parametrize("command", ["status", "reconcile"])
def test_it_is_reported_when_nothing_else_is_wrong(
    tmp_path: Path, command: str
) -> None:
    place = site(tmp_path / "s")
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    machine = _machine(place, tmp_path, 9)
    healthy = machine.run(command, machine.config(), "--json")
    assert (healthy.exit_code, contradictions(healthy)) == (0, [])
    wrong_key(place.access.root)
    said = machine.run(command, machine.config(), "--json")
    assert said.exit_code == (0 if command == "status" else ISSUES_EXIT)
    (issue,) = contradictions(said)
    assert (issue["qualified_id"], issue["command"]) == ("vast:9", None)
    assert "host-key record vast:8" in str(issue["action"])


def test_swapped_records_are_one_issue_until_none_is_left(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    for native in ("9", "12"):
        adopted(place.bound, native, ResourceKind.INSTANCE)
    machine = _machine(place, tmp_path, 9, 12)
    swap_slots(place.access.root, "9", "12")
    (both,) = contradictions(machine.run("status", machine.config(), "--json"))
    action = str(both["action"])
    for native in ("9", "12"):
        assert action.count(f"instance record vast:{native} ") == 1
    assert both["label"] is None
    for native, remaining in (("9", 1), ("12", 0)):
        done = force(operator(place, tmp_path), native)
        assert done.exit_code == 0, (done.stderr, done.exception)
        said = machine.run("status", machine.config(), "--json")
        assert len(contradictions(said)) == remaining


@pytest.mark.parametrize("command", ["status", "reconcile"])
def test_an_interrupted_key_removal_alone_is_not_reported(
    tmp_path: Path, command: str
) -> None:
    place = site(tmp_path / "s")
    destroyed(place.bound, live(adopted(place.bound, "9", ResourceKind.INSTANCE)))
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    machine = _machine(place, tmp_path, 12)
    said = machine.run(command, machine.config(), "--json")
    assert contradictions(said) == []
