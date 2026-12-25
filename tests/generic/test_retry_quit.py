#!/usr/bin/env python3
# Check retry-or-quit settlement of a cleaned-up failed rental with make pytest.
"""The writer is free while asking; an answer only releases the unclear attempt."""

import io
from typing import TYPE_CHECKING, Never

import pytest
from create_attempt_support import count
from fake_terminal import FakeTerminal, unexpected_prompt
from rental_recovery_support import tries
from retry_quit_support import Scene, earned, released, untouched
from settle_attempt_support import FakeLookup, Operator, status

from compute_ops.core.retry_quit_choice import Disposition, Terminal
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.locks import writer
from compute_ops.core.state.release_evidence import ReleaseReason
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

CASES = [
    ("retry", Disposition.RETRY, ReleaseReason.RETRY),
    ("quit", Disposition.QUIT, ReleaseReason.QUIT),
]


def end_of_input(_: str) -> Never:
    """Behave like a closed standard input."""
    raise EOFError


@pytest.mark.parametrize(("word", "disposition", "reason"), CASES)
def test_the_answer_is_asked_unlocked_and_only_releases(
    installed_bound: Bound,
    word: str,
    disposition: Disposition,
    reason: ReleaseReason,
) -> None:
    ticket, root, free = earned(installed_bound), installed_bound.root, []

    def probe() -> None:
        with writer(root):
            free.append(True)

    before = (count(installed_bound, "attempt"), tries(installed_bound))
    lookup = FakeLookup([CompleteNegative()])
    scene = Scene(installed_bound, ticket, lookup, Operator(word, probe))
    outcome = scene.decide()
    assert (outcome.disposition, free, scene.operator.asked) == (disposition, [True], 1)
    assert (outcome.fresh_preview_required, len(lookup.calls)) == (word == "retry", 1)
    saved = released(installed_bound, ticket)
    assert saved is not None
    assert (saved.attempt_id, saved.reason) == (ticket.attempt_id, reason)
    assert status(root, ticket.attempt_id) is AttemptStatus.RELEASED
    assert (count(installed_bound, "attempt"), tries(installed_bound)) == before
    assert "may still succeed later and bill" in scene.out.getvalue()
    assert ticket.label in outcome.report
    needle = installed_bound.account.account_id if word == "quit" else "fresh preview"
    assert needle in outcome.report


def test_no_terminal_asks_and_reads_nothing_but_names_forget(
    installed_bound: Bound,
) -> None:
    lookup = FakeLookup([CompleteNegative()])
    scene = Scene(installed_bound, earned(installed_bound), lookup, Operator())
    outcome = scene.decide(Terminal(unexpected_prompt, scene.out, io.StringIO()))
    assert outcome.disposition is Disposition.UNRESOLVED
    forget = f"{DEFAULT_TOOL_IDENTITY.command_name} forget --rental-attempt"
    assert f"{forget} {scene.ticket.attempt_id}" in outcome.report
    assert (scene.out.getvalue(), scene.clock.slept, lookup.calls) == ("", [], [])
    assert scene.listing.reads == 0
    assert untouched(installed_bound, scene.ticket)


@pytest.mark.parametrize("reply", ["", "yes", "y", "advance", "retry later"])
def test_only_the_exact_words_choose(installed_bound: Bound, reply: str) -> None:
    lookup = FakeLookup([CompleteNegative()])
    scene = Scene(installed_bound, earned(installed_bound), lookup, Operator(reply))
    assert scene.decide().disposition is Disposition.UNRESOLVED
    assert (scene.operator.asked, lookup.calls) == (1, [])
    assert untouched(installed_bound, scene.ticket)


def test_end_of_input_leaves_the_attempt_unresolved(installed_bound: Bound) -> None:
    lookup = FakeLookup([CompleteNegative()])
    scene = Scene(installed_bound, earned(installed_bound), lookup, Operator())
    ended = Terminal(end_of_input, scene.out, FakeTerminal())
    assert scene.decide(ended).disposition is Disposition.UNRESOLVED
    assert untouched(installed_bound, scene.ticket)
