#!/usr/bin/env python3
# Check connection failures are told apart by what ssh said.
"""Tests for telling apart the reasons a connection to an instance failed."""

from vast_engine.command_runner import CommandResult
from vast_engine.ssh_diagnosis import diagnose
from vast_engine.ssh_transport import Reachability


def test_a_refused_key_is_told_apart_from_an_instance_still_booting() -> None:
    refused = diagnose(CommandResult(255, "", "Permission denied (publickey)."))
    said = "ssh: connect to host: Connection refused"
    booting = diagnose(CommandResult(255, "", said))
    assert refused.outcome is Reachability.REFUSED
    assert booting.outcome is Reachability.UNREACHABLE


def test_a_changed_host_key_is_its_own_outcome() -> None:
    said = "@@@@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @@@@"
    assert diagnose(CommandResult(255, "", said)).outcome is Reachability.KEY_CHANGED


def test_an_unfamiliar_complaint_counts_as_not_ready_rather_than_hopeless() -> None:
    puzzling = diagnose(CommandResult(255, "", "kex_exchange_identification: banner"))
    assert puzzling.outcome is Reachability.UNREACHABLE


def test_a_connection_that_worked_is_ready() -> None:
    assert diagnose(CommandResult(0, "", "")).outcome is Reachability.READY
