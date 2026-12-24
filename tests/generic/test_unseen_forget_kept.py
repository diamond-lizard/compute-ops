#!/usr/bin/env python3
# Check what forgetting says about a reused volume, and forgetting under recovery.
"""Real state; only the provider wire and the operator are scripted."""

import io
from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY
from destroy_ledger import recorded
from destroy_records import instance, reused_rental
from destroy_recovery_support import restore
from destroy_support import site
from fake_terminal import FakeTerminal
from forget_support import answered, forget
from sighting_support import unseen
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.forgetting import ForgetDeclinedError
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

INSTANCE = ResourceKind.INSTANCE


def test_a_reused_volume_is_kept_without_a_command_to_delete_it(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    reused_rental(place, unseen=True)
    said = io.StringIO()

    def yes(prompt: str) -> str:
        said.write(prompt)
        return "yes"

    confirm = Confirmation(ask=yes, output=said, input_stream=FakeTerminal())
    lines = forget(place, INSTANCE, 9, EMPTY, EMPTY, confirmation=confirm)
    assert lines[-1] == "volume vast:11 was attached to it and is kept"
    assert "vast:11 was attached to it" in said.getvalue()
    assert "destroy-volume" not in said.getvalue()
    assert recorded(place) == (("volume", "11"),)


def test_the_question_asks_for_the_console_and_warns_of_charges(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    said = io.StringIO()
    confirm = Confirmation(ask=lambda _: "no", output=said, input_stream=FakeTerminal())
    with pytest.raises(ForgetDeclinedError):
        forget(place, INSTANCE, 9, EMPTY, EMPTY, confirmation=confirm)
    assert "Check the provider's console before agreeing" in said.getvalue()
    assert "may still exist and be billing" in said.getvalue()
    assert unseen(place.access.root) == ["9"]


def test_it_can_be_forgotten_during_recovery_which_stays_pending(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    restore(place)
    forget(place, INSTANCE, 9, EMPTY, EMPTY, confirmation=answered())
    assert (unseen(place.access.root), recorded(place)) == ([], ())
    with viewed(place.access.root) as db:
        assert pending_recovery(db) is not None
