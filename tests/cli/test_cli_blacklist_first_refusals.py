#!/usr/bin/env python3
# Fail a first blacklist add before and after its question, with make pytest.
"""An account which cannot be proven as shown publishes nothing."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cli_blacklist_first_support import QUESTION, desk, refused_add
from fake_transport import ScriptedTransport, refused
from state_support import ACCOUNT

from compute_ops.providers.vast.account_access import personal_account_verifier

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient

UNPROVEN = "could not be shown to belong to a personal account"


def _asked_of_vast(client: VastClient) -> VerifiedAccount | None:
    """Ask the real verifier, which the scripted wire refuses."""
    return personal_account_verifier(lambda: ACCOUNT.verified_at)(client)


def test_an_unproven_account_is_not_asked(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes", proof=None)
    said = refused_add(operator)
    assert f"{UNPROVEN}; team keys are not supported; no state" in said
    assert operator.prompts == []
    assert not operator.root.exists()


def test_a_provider_error_before_the_question_is_one_line(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")
    wire = ScriptedTransport([refused(401, "auth_error", "no")])
    operator.wire, operator.verifier = wire, _asked_of_vast
    said = refused_add(operator)
    assert said.startswith("Error: ")
    assert said.count("\n") == 1
    assert (operator.prompts, len(wire.requests)) == ([], 1)
    assert not operator.root.exists()


@pytest.mark.parametrize("later", [None, "0009:other"], ids=["unproven", "changed"])
def test_another_proof_after_the_question_publishes_nothing(
    tmp_path: Path, later: str | None
) -> None:
    operator = desk(tmp_path, "yes")

    def prove(_: VastClient) -> VerifiedAccount | None:
        if not operator.prompts:
            return ACCOUNT
        return None if later is None else replace(ACCOUNT, account_id=later)

    operator.verifier = prove
    assert "no state was published" in refused_add(operator)
    assert len(operator.prompts) == 1


def test_a_provider_error_after_the_question_publishes_nothing(
    tmp_path: Path,
) -> None:
    operator = desk(tmp_path, "yes")
    wire = ScriptedTransport([refused(401, "auth_error", "no")])
    operator.wire = wire

    def prove(client: VastClient) -> VerifiedAccount | None:
        return _asked_of_vast(client) if operator.prompts else ACCOUNT

    operator.verifier = prove
    said = refused_add(operator)
    assert QUESTION in said
    assert said.splitlines()[-1].startswith("Error: ")
    assert (len(operator.prompts), len(wire.requests)) == (1, 1)
