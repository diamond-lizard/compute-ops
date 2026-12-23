#!/usr/bin/env python3
# Refuse every unproven host-key replacement and leave local trust untouched.
"""A refusal changes no stamp, key row, pending intent or slot file byte."""

import io
from typing import TYPE_CHECKING

import pytest
from checked_support import ACCOUNT
from host_key_approval import Approval
from host_key_scene import OLD, line, scene
from host_key_state import refused, trusts
from state_fixtures import committed

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path


def test_an_observed_key_other_than_the_supplied_one_is_refused(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, observed=(line("third"),))
    approval = Approval()
    refused(this, confirmation=approval.confirmation(), match="not provably")
    assert approval.prompts == []
    assert trusts(this, OLD)


@pytest.mark.parametrize(
    "observed",
    [line("second", "[other]:22"), line("second") + line("second"), b""],
)
def test_an_inexact_observation_is_refused(tmp_path: Path, observed: bytes) -> None:
    refused(scene(tmp_path, observed=(observed,)))


def test_a_wrong_expected_old_key_is_refused_before_anything_is_observed(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    refused(this, this.request(old="SHA256:other"), match="expected old key")
    assert this.observer.calls == []


def test_a_new_key_equal_to_the_old_one_is_no_replacement(tmp_path: Path) -> None:
    this = scene(tmp_path)
    refused(this, this.request(new=OLD), match="must differ")
    assert this.transport.requests == []


def test_advance_consent_is_refused_before_the_provider_is_read(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    refused(this, confirmation=Confirmation(given_in_advance=True), match="now")
    assert this.transport.requests == []


def test_a_declined_answer_changes_nothing(tmp_path: Path) -> None:
    this = scene(tmp_path)
    approval = Approval("no")
    refused(this, confirmation=approval.confirmation(), match="declined")
    assert len(approval.prompts) == 1


def test_no_terminal_and_no_advance_consent_is_refused(tmp_path: Path) -> None:
    this = scene(tmp_path)
    silent = Confirmation(input_stream=io.StringIO(), output=io.StringIO())
    refused(this, confirmation=silent, error=ConfirmationRequiredError)


def test_an_unverifiable_account_stops_before_the_provider_is_read(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, accounts=(None,))
    refused(this, match="could not be shown to belong")
    assert this.transport.requests == []


def test_another_account_is_refused(tmp_path: Path) -> None:
    other = VerifiedAccount("vast", "8", 1)
    refused(scene(tmp_path, accounts=(other,)), match="Account binding mismatch")


def test_a_slot_without_a_recorded_key_is_refused(tmp_path: Path) -> None:
    this = scene(tmp_path)
    with writer(this.root) as owner, committed(owner, ACCOUNT) as db:
        db.execute("DELETE FROM host_key")
    refused(this, match="not current")
