#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_live_composition.py
"""The verifiers the installed commands are composed with are the real one."""

import time
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from ownership_wire import Owned

from compute_ops.cli.marketplace import live_host
from compute_ops.cli.report_host import live_report_host
from compute_ops.providers.vast.setup_provider_probe import live_setup_services

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.vast.checked_connection import AccountVerifier

COMPOSED: dict[str, Callable[[], AccountVerifier]] = {
    "setup-factory": lambda: live_setup_services().verify,
    "marketplace": lambda: live_host().services.verify,
    "report": lambda: live_report_host().verify,
}


@pytest.mark.parametrize("composed", COMPOSED)
def test_a_live_verifier_proves_a_personal_account_now(composed: str) -> None:
    wire = Owned(ScriptedTransport([]), account=123)
    before = time.time_ns() // 1000
    proof = COMPOSED[composed]()(scripted_client(wire))
    assert proof is not None
    assert (proof.provider, proof.account_id) == ("vast", "123")
    assert before <= proof.verified_at <= time.time_ns() // 1000
    assert len(wire.requests) == 2


@pytest.mark.parametrize("composed", COMPOSED)
def test_a_live_verifier_refuses_a_team_key(composed: str) -> None:
    wire = Owned(ScriptedTransport([]), team=5)
    assert COMPOSED[composed]()(scripted_client(wire)) is None
    assert len(wire.requests) == 2
