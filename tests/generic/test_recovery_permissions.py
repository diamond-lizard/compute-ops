#!/usr/bin/env python3
# Check the one confirmation policy every recovery-permitted action shares.
"""Advance consent, a missing answer and the end of input never count in recovery."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import deletes
from destroy_ledger import deletions
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_transport import ScriptedTransport
from recovery_permissions_support import Answers, destroy_kind, gated, restored_kind
from shown_support import shown
from state_fixtures import ScriptedOwner

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.recovery_permissions import ask
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def answering(reply: str | None, *, terminal: bool) -> tuple[Confirmation, io.StringIO]:
    """Return a confirmation whose asker gives this reply, or hits the end of input."""
    out = io.StringIO()

    def asker(_: str) -> str:
        if reply is None:
            raise EOFError
        return reply

    stream = FakeTerminal() if terminal else io.StringIO()
    return Confirmation(ask=asker, output=out, input_stream=stream), out


def test_advance_consent_is_refused_before_anything_is_shown_or_asked() -> None:
    out = io.StringIO()
    advance = Confirmation(given_in_advance=True, ask=unexpected_prompt, output=out)
    with pytest.raises(StateError, match="omit advance consent"):
        ask("destroy it", "the summary", advance, recovering=True)
    assert out.getvalue() == ""


def test_with_nobody_to_ask_recovery_names_itself_and_not_advance_consent() -> None:
    silent = Confirmation(output=io.StringIO(), input_stream=io.StringIO())
    with pytest.raises(ConfirmationRequiredError) as caught:
        ask("destroy it", "the summary", silent, recovering=True)
    assert "Restoration recovery is active" in str(caught.value)
    assert "Give confirmation in advance" not in str(caught.value)


@pytest.mark.parametrize("terminal", [True, False])
def test_a_yes_from_a_terminal_or_an_injected_asker_agrees(*, terminal: bool) -> None:
    confirmation, out = answering("yes", terminal=terminal)
    assert ask("destroy it", "the summary", confirmation, recovering=True)
    assert "Restoration recovery is active" in out.getvalue()
    assert "the summary" in out.getvalue()


@pytest.mark.parametrize("reply", ["no", "", "ye", None])
def test_a_decline_or_the_end_of_input_is_not_agreement(reply: str | None) -> None:
    confirmation, _ = answering(reply, terminal=True)
    assert not ask("destroy it", "the summary", confirmation, recovering=True)


def test_outside_recovery_the_ordinary_rules_are_unchanged() -> None:
    silent = Confirmation(output=io.StringIO(), input_stream=io.StringIO())
    with pytest.raises(ConfirmationRequiredError, match="Give confirmation in advance"):
        ask("destroy it", "the summary", silent, recovering=False)
    confirmation, _ = answering("no", terminal=False)
    with pytest.raises(ConfirmationRequiredError):
        ask("destroy it", "the summary", confirmation, recovering=False)
    advance = Confirmation(given_in_advance=True, output=io.StringIO())
    assert ask("destroy it", "the summary", advance, recovering=False)


@pytest.mark.parametrize("kind", [ResourceKind.INSTANCE, ResourceKind.VOLUME])
def test_an_answer_for_another_account_or_target_is_refused_unsent(
    tmp_path: Path, kind: ResourceKind
) -> None:
    place = restored_kind(tmp_path, kind)
    stranger = replace(place.bound.account, account_id="someone-else")
    owners = ScriptedOwner((place.bound.account, stranger))
    elsewhere = replace(place, access=replace(place.access, verify=owners))
    transport, operator = ScriptedTransport([]), Answers()
    with pytest.raises(StateError, match="different resource or account"):
        destroy_kind(elsewhere, kind, transport, operator.plan(place))
    other = 10 if kind is ResourceKind.INSTANCE else 12
    plan, preview = operator.plan(place), shown(place, kind, other)
    with pytest.raises(StateError, match="different resource or account"):
        destroy_kind(place, kind, transport, plan, preview)
    assert (deletes(transport.requests), deletions(place)) == ([], ())
    assert (operator.asked, gated(place)) == (1, True)
