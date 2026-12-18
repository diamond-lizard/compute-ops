#!/usr/bin/env python3
# Check the account is proven by the injected verifier and never taken on trust.
"""A stale stored proof is ignored; another or unverifiable account runs nothing."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import STALE, ScriptedVerifier, provider
from checked_support import ACCOUNT, RecordingRunner, kept_pin

from vast_engine.checked_connection import run_checked
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.schema import StateError
from vast_engine.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from pathlib import Path


def test_the_stored_proof_is_ignored_in_favour_of_the_verifier(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    access, _ = provider(held)
    runner = RecordingRunner()
    run_checked(access, held.identity, "uptime", runner)
    assert access.pins.proof == STALE != ACCOUNT
    assert len(runner.commands) == 1


def test_another_account_is_refused_and_nothing_runs(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=True)
    other = ScriptedVerifier(VerifiedAccount("vast", "8", 1))
    access, _ = provider(held, verifier=other)
    runner = RecordingRunner()
    with pytest.raises(StateError, match="Account binding mismatch"):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []


def test_an_unverifiable_account_stops_before_the_provider_is_read(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    access, transport = provider(held, verifier=ScriptedVerifier(None))
    runner = RecordingRunner()
    with pytest.raises(UnverifiedPinError, match="could not be verified"):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []
    assert transport.requests == []


def test_a_proof_for_another_provider_is_refused(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=True)
    foreign = ScriptedVerifier(VerifiedAccount("another", "7", 1))
    access, _ = provider(held, verifier=foreign)
    runner = RecordingRunner()
    with pytest.raises(UnverifiedPinError):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []
