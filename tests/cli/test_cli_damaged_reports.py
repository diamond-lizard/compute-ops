#!/usr/bin/env python3
# Check reports offer only forced forgetting where saved records disagree.
"""Real state and commands; only the wire and the owner are fakes."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_damaged_identity_support import RENAMED, label_of
from cli_damaged_records_support import damaged
from cli_report_support import Machine
from cli_report_wire import Listings
from cli_resource_action_destroy_support import DESTROY
from cli_resource_action_support import Desk
from destroy_records import instance
from destroy_support import site
from destroy_transports import Crashing
from fake_transport import ok

from compute_ops.core.reports.report_types import ISSUES_EXIT

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

UNFIT = "Its saved records do not fit together, so compute-ops can neither"
CONSOLE = "Destroy it in the Vast console if it is not needed."
COMMANDS = ("destroy-instance vast:9", "adopt --instance vast:9")
FORCE = "'compute-ops forget --instance vast:9 --force'"


def _cut_destroy(place: Site, folder: Path) -> None:
    live = ok('{"instances": {"id": 9}}')
    wire = Crashing([live, live])
    at = Desk(folder, place.access.root, wire, place.bound.account)
    cut = at.invoke(DESTROY, "vast:9", "--yes")
    assert isinstance(cut.exception, RuntimeError), cut.stderr


@pytest.mark.parametrize("command", ["status", "reconcile"])
@pytest.mark.parametrize(
    ("unseen", "listed", "pending"),
    [(False, True, False), (True, False, False), (False, True, True)],
)
def test_a_report_names_the_console_then_force(
    tmp_path: Path, command: str, *, unseen: bool, listed: bool, pending: bool
) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=unseen)
    if pending:
        _cut_destroy(place, tmp_path)
    rows = [{"id": 9, "label": label_of(place)}] if listed else []
    root, proof = place.access.root, place.bound.account
    machine = Machine(tmp_path, root, proof, Listings(rows=rows))
    after = 0 if command == "status" else ISSUES_EXIT
    damaged(root, RENAMED.replace("'8'", "'1'"))
    text = machine.run(command, machine.config())
    structured = machine.run(command, machine.config(), "--json")
    assert (text.exit_code, structured.exit_code) == (after, after)
    for said in (text.stdout, structured.stdout):
        assert UNFIT in said
        assert CONSOLE in said
        assert FORCE in said
        assert "recorded it as forgotten" not in said
        assert all(named not in said for named in COMMANDS)
    issues = json.loads(structured.stdout)["issues"]
    mine = [item for item in issues if item["qualified_id"] == "vast:9"]
    assert mine
    assert all(item["command"] is None for item in mine)
