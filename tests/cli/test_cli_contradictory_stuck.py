#!/usr/bin/env python3
# Check contradicting records which no command can discard.
"""Real state and commands; only the wire, the owner and operator are fakes."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged, refusal, value
from cli_forced_forget_damage import wrong_key
from cli_forced_forget_support import operator
from cli_rent_support import Machine as Renter
from cli_report_support import Machine
from cli_report_wire import Listings
from destroy_records import fresh_rental, instance
from destroy_support import site
from resource_fixtures import adopted, destroyed, live
from test_cli_contradictory_reports import contradictions

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.reports.report_types import INCOMPLETE_EXIT
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

STUCK = (
    "Destroy the instance in the Vast console if it is not needed. No command "
    "can clear these records, so this state cannot rent again."
)
UNHELD = "UPDATE resource SET attempt_id = NULL, provenance = 'manual' "
BORROWED = (
    "UPDATE resource SET attempt_id = "
    "(SELECT attempt_id FROM attempt WHERE kind = 'volume') WHERE kind = 'instance'"
)


def _action(machine: Machine) -> str:
    """Return the advice of the one contradiction which ``status`` reports."""
    said = machine.run("status", machine.config(), "--json")
    assert said.exit_code == INCOMPLETE_EXIT, (said.stderr, said.exception)
    (issue,) = contradictions(said)
    return str(issue["action"])


def test_without_its_rental_no_command_is_named(tmp_path: Path) -> None:
    renter = Renter(tmp_path)
    done = renter.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    root, proof = renter.rig.access.root, renter.rig.owner.account
    rows = [{"id": 4242, "label": value(root, "SELECT label FROM attempt")}]
    wrong_key(root)
    # The report cannot read startup evidence which has no rental.
    damaged(root, "DELETE FROM readiness")
    damaged(root, "DELETE FROM rental")
    action = _action(Machine(tmp_path, root, proof, Listings(rows=rows)))
    assert STUCK in action
    assert "--force" not in action
    refused = renter.run("vast:77", "--yes")
    assert refused.exit_code == 1, (refused.stderr, refused.exception)
    assert STUCK in refused.stderr
    assert renter.creates() == 1


def test_a_healthy_record_is_not_named_for_a_stuck_one(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    root = place.access.root
    destroyed(place.bound, live(adopted(place.bound, "12", ResourceKind.INSTANCE)))
    damaged(root, "UPDATE pin_slot SET state = 'retired'")
    instance(place)
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    damaged(root, "DELETE FROM readiness")
    damaged(root, "DELETE FROM rental")
    damaged(root, "UPDATE resource SET slot = 1 WHERE native_id = '9'")
    machine = Machine(tmp_path, root, place.bound.account, Listings())
    said = machine.run("status", machine.config(), "--json")
    assert said.exit_code == INCOMPLETE_EXIT, (said.stderr, said.exception)
    (issue,) = contradictions(said)
    assert issue["qualified_id"] == "vast:9"
    assert STUCK in str(issue["action"])
    assert "--force" not in str(issue["action"])


def test_a_volume_attempt_is_not_offered_to_force(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    damaged(root, UNHELD + "WHERE kind = 'volume'")
    damaged(root, BORROWED)
    machine = Machine(tmp_path, root, place.bound.account, Listings())
    action = _action(machine)
    assert STUCK in action
    assert "--force" not in action
    at = operator(place, tmp_path)
    said = refusal(at, forget_command, "--instance", "vast:9", "--force")
    assert "The saved record of instance vast:9 names an attempt" in said
    assert at.prompts == []
