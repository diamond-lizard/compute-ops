#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_damaged_instance_unseen.py
"""Unseen and returned instances are handled over a damaged price."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged
from cli_report_support import Machine
from cli_report_wire import Listings
from cli_resource_action_destroy_support import DESTROY, desk
from cli_resource_action_support import Desk
from damaged_rate_support import HOURLY, UNKNOWN, saved_rates
from destroy_answers import DELETED, EMPTY, GONE
from destroy_records import instance
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from returned_adoption_support import vanished
from vast_adoption_support import listing, row, single

from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path


def test_an_unlisted_instance_is_sent_to_with_an_unknown_price(
    tmp_path: Path,
) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    root = place.access.root
    damaged(root, HOURLY)
    before = saved_rates(root)
    at = desk(place, tmp_path, GONE, GONE, EMPTY, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert f"Recorded: accepted {UNKNOWN}" in done.stderr
    assert saved_rates(root) == before


def test_reconcile_names_an_unseen_instance_with_an_unknown_price(
    tmp_path: Path,
) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    root = place.access.root
    damaged(root, HOURLY)
    before = saved_rates(root)
    machine = Machine(tmp_path, root, place.bound.account, Listings())
    done = machine.run("reconcile", machine.config(), "--json")
    assert done.exit_code == 4, (done.stderr, done.exception)
    assert f"be billing at {UNKNOWN}" in done.stdout
    assert saved_rates(root) == before


def test_a_returned_instance_is_reported_then_adopted(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    found = instance(place)
    vanished(place, found)
    label = found.target.label
    root = place.access.root
    damaged(root, HOURLY)
    before = saved_rates(root)
    wire = Listings(rows=[row(9, label)])
    machine = Machine(tmp_path, root, place.bound.account, wire)
    done = machine.run("reconcile", machine.config(), "--json")
    assert done.exit_code == 4, (done.stderr, done.exception)
    assert f"accepted rate {UNKNOWN}" in done.stdout
    answers = [single(9, label), listing([row(9, label)], 1)] * 2
    scripted = ScriptedTransport([ok(text) for text in answers])
    at = Desk(tmp_path, root, scripted, place.bound.account, ["yes"])
    kept = at.invoke(adopt_command, "--instance", "vast:9")
    assert kept.exit_code == 0, (kept.stderr, kept.exception)
    assert "Recorded instance vast:9 (returned_instance)." in kept.stdout
    assert saved_rates(root) == before
