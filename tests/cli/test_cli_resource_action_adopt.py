#!/usr/bin/env python3
# Check adoption records a labelled instance only after an interactive answer.
"""Real state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_support import Desk
from destroy_ledger import recorded
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from vast_adoption_support import later_page

from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path


def test_a_labelled_instance_is_adopted_after_consent(tmp_path: Path) -> None:
    place = site(tmp_path / "site")
    wire = ScriptedTransport([ok(text) for text in later_page() * 2])
    at = Desk(tmp_path, place.bound.root, wire, place.bound.account, ["yes"])
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    assert "Recorded instance vast:9 (manual)." in done.stdout
    assert "record-host-key vast:9" in done.stdout
    assert recorded(place) == (("instance", "9"),)


def test_a_declined_adoption_records_nothing(tmp_path: Path) -> None:
    place = site(tmp_path / "site")
    wire = ScriptedTransport([ok(text) for text in later_page()])
    at = Desk(tmp_path, place.bound.root, wire, place.bound.account, ["no"])
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 1
    assert "nothing was recorded" in done.stderr
    assert recorded(place) == ()
