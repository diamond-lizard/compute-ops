#!/usr/bin/env python3
# Check forget commands discard only what a fresh complete listing disproves.
"""Real state and attempts; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_support import Desk
from destroy_answers import EMPTY, LISTING
from destroy_ledger import recorded
from destroy_records import instance
from fake_transport import ScriptedTransport
from settle_attempt_support import pending, status
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.state.attempts import AttemptStatus

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def test_a_vanished_instance_is_forgotten_once_confirmed(
    installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    wire = ScriptedTransport([EMPTY, EMPTY])
    proof = installed_site.bound.account
    at = Desk(tmp_path, installed_site.access.root, wire, proof, ["yes"])
    done = at.invoke(forget_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    assert "Forgot what was recorded about instance vast:9" in done.stdout
    assert recorded(installed_site) == ()


def test_a_listed_instance_is_kept(installed_site: Site, tmp_path: Path) -> None:
    instance(installed_site)
    wire = ScriptedTransport([LISTING])
    proof = installed_site.bound.account
    at = Desk(tmp_path, installed_site.access.root, wire, proof, ["yes"])
    done = at.invoke(forget_command, "--instance", "vast:9")
    assert done.exit_code == 1
    assert "still lists" in done.stderr
    assert at.prompts == []
    assert recorded(installed_site) == (("instance", "9"),)


def test_an_attempt_is_released_through_its_stored_provider(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path)
    wire = ScriptedTransport([EMPTY, EMPTY, EMPTY, EMPTY])
    at = Desk(tmp_path, bound.root, wire, ACCOUNT, ["yes"])
    done = at.invoke(forget_command, "--rental-attempt", attempt.attempt_id)
    assert done.exit_code == 0, done.stderr
    assert "may still succeed later and bill" in done.stdout
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED


def test_an_unknown_attempt_reads_no_credential(
    installed_site: Site, tmp_path: Path
) -> None:
    wire = ScriptedTransport([])
    proof = installed_site.bound.account
    at = Desk(tmp_path, installed_site.access.root, wire, proof)
    done = at.invoke(forget_command, "--rental-attempt", "0" * 32)
    assert done.exit_code == 1
    assert at.entries == []
