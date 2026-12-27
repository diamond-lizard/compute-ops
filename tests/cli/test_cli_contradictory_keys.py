#!/usr/bin/env python3
# Check how a set is named where a slot was reused or a record is lost.
"""Real state and commands; only the wire, the owner and operator are fakes."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_identity_support import label_of
from cli_damaged_records_support import damaged, value
from cli_forced_forget_support import force, operator
from cli_report_support import Machine
from cli_report_wire import Listings
from destroy_records import instance
from destroy_support import site
from resource_fixtures import adopted
from state_fixtures import viewed
from test_cli_contradictory_reports import contradictions

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

KEPT = (
    "SELECT r.*, p.* FROM resource r JOIN pin_slot p USING (slot) "
    "WHERE r.native_id = '12'"
)


def kept(root: Path) -> list[tuple[object, ...]]:
    """Return what is saved of record 12 and its slot."""
    with viewed(root) as db:
        return [tuple(row) for row in db.execute(KEPT)]


def test_a_healthy_record_is_never_the_one_named(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    root = place.access.root
    for native in ("12", "9"):
        adopted(place.bound, native, ResourceKind.INSTANCE)
    gone = operator(place, tmp_path).invoke(forget_command, "--instance", "vast:12")
    assert gone.exit_code == 0, (gone.stderr, gone.exception)
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    rows: list[dict[str, object]] = []
    for number in (9, 12):
        sql = f"SELECT label FROM resource WHERE native_id = '{number}'"  # noqa: S608
        rows.append({"id": number, "label": value(root, sql)})
    damaged(root, "UPDATE resource SET slot = 1 WHERE native_id = '9'")
    wire = Listings(rows=rows)
    machine = Machine(tmp_path, root, place.bound.account, wire)
    (issue,) = contradictions(machine.run("status", machine.config(), "--json"))
    assert issue["qualified_id"] == "vast:9"
    assert "'compute-ops forget --instance vast:9 --force'" in str(issue["action"])
    before = kept(root)
    done = force(operator(place, tmp_path), "9")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert kept(root) == before
    assert contradictions(machine.run("status", machine.config(), "--json")) == []


@pytest.mark.parametrize("command", ["status", "reconcile"])
def test_a_key_alone_names_its_rental_attempt(tmp_path: Path, command: str) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root, label = place.access.root, label_of(place)
    damaged(root, "DELETE FROM resource")
    machine = Machine(tmp_path, root, place.bound.account, Listings())
    text = machine.run(command, machine.config())
    (issue,) = contradictions(machine.run(command, machine.config(), "--json"))
    named = f"rental attempt vast:9 (label {label})"
    assert issue["label"] == label
    assert named in str(issue["action"])
    assert named in text.stdout
