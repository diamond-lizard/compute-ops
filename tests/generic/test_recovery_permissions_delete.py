#!/usr/bin/env python3
# Check explicit destroys under restoration recovery: both kinds, consent and scope.
"""No prompt, send or record unless a fresh interactive answer stands."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LISTED, LIVE, deletes
from destroy_ledger import deletions
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_transport import ScriptedTransport
from recovery_execution_support import actions
from recovery_permissions_support import Answers, destroy_kind, gated, restored_kind

from compute_ops.core.confirmation import Confirmation, ConfirmationRequiredError
from compute_ops.core.destruction import DestructionDeclinedError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

type Make = Callable[[io.StringIO], Confirmation]
KINDS = [ResourceKind.INSTANCE, ResourceKind.VOLUME]


def advance(out: io.StringIO) -> Confirmation:
    """Consent given in advance, with an asker that must never be used."""
    return Confirmation(given_in_advance=True, ask=unexpected_prompt, output=out)


def nobody(out: io.StringIO) -> Confirmation:
    """No terminal and only the default asker: there is nobody to ask."""
    return Confirmation(output=out, input_stream=io.StringIO())


def terminal(reply: str | None) -> Make:
    """Answer at a terminal; ``None`` is its input ending."""
    return lambda out: Confirmation(
        ask=Answers(reply), output=out, input_stream=FakeTerminal()
    )


# the confirmation, the refusal it meets and the message of that refusal
REFUSALS = [
    (advance, StateError, "omit advance consent"),
    (nobody, ConfirmationRequiredError, "Restoration recovery"),
    (terminal("no"), DestructionDeclinedError, "not confirmed"),
    (terminal(None), DestructionDeclinedError, "not confirmed"),
]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(("how", "error", "match"), REFUSALS)
def test_a_refusal_sends_nothing_records_nothing_and_keeps_the_gate(
    tmp_path: Path, kind: ResourceKind, how: Make, error: type[Exception], match: str
) -> None:
    place = restored_kind(tmp_path, kind)
    out, transport = io.StringIO(), ScriptedTransport([])
    plan = replace(place.plan(), confirmation=how(out))
    with pytest.raises(error, match=match):
        destroy_kind(place, kind, transport, plan)
    assert bool(out.getvalue()) is (how is not advance)
    assert deletes(transport.requests) == []
    assert (deletions(place), actions(place.bound.root)) == ((), [])
    assert gated(place)


@pytest.mark.parametrize("kind", KINDS)
def test_an_injected_asker_without_a_terminal_destroys_but_never_lifts_the_gate(
    tmp_path: Path, kind: ResourceKind
) -> None:
    place = restored_kind(tmp_path, kind)
    found = LIVE if kind is ResourceKind.INSTANCE else LISTED
    listing = [EMPTY] if kind is ResourceKind.INSTANCE else []
    operator, transport = Answers(), ScriptedTransport([found, DELETED, *listing])
    destroy_kind(place, kind, transport, operator.plan(place, terminal=False))
    native = "9" if kind is ResourceKind.INSTANCE else "11"
    assert (operator.asked, len(deletes(transport.requests))) == (1, 1)
    assert deletions(place) == ((kind.value, native, "deleted"),)
    assert gated(place)
