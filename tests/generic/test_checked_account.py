#!/usr/bin/env python3
# Check the account is proven by the injected verifier and never taken on trust.
"""A stale stored proof is ignored; another or unverifiable account runs nothing."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import STALE, ScriptedVerifier, provider
from checked_support import ACCOUNT, RecordingRunner

from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.checked_connection import run_checked

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from retrieval_support import Pinned


def test_the_stored_proof_is_ignored_in_favour_of_the_verifier(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    access, _ = provider(held)
    runner = RecordingRunner()
    run_checked(access, held.identity, "uptime", runner)
    assert access.pins.proof == STALE != ACCOUNT
    assert len(runner.commands) == 1


def test_another_account_is_refused_and_nothing_runs(cloned_pin: Pinned) -> None:
    held = cloned_pin
    other = ScriptedVerifier(VerifiedAccount("vast", "8", 1))
    access, _ = provider(held, verifier=other)
    runner = RecordingRunner()
    with pytest.raises(StateError, match="Account binding mismatch"):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []


def test_an_unverifiable_account_stops_before_the_provider_is_read(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    access, transport = provider(held, verifier=ScriptedVerifier(None))
    runner = RecordingRunner()
    with pytest.raises(UnverifiedPinError, match="could not be shown to belong"):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []
    assert transport.requests == []


def test_a_proof_for_another_provider_is_refused(cloned_pin: Pinned) -> None:
    held = cloned_pin
    foreign = ScriptedVerifier(VerifiedAccount("another", "7", 1))
    access, _ = provider(held, verifier=foreign)
    runner = RecordingRunner()
    with pytest.raises(UnverifiedPinError):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []
