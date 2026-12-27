#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_unshown_question.py
"""A retry question which cannot be shown is unanswered and loses no report."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

from fake_terminal import FakeTerminal, unexpected_prompt
from rent_lifecycle_support import Voices, rent_at
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.retry_quit_choice import Disposition, Terminal, choose

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_types import Askers


def closed() -> io.StringIO:
    """Return a stream which was already closed."""
    stream = io.StringIO()
    stream.close()
    return stream


def test_a_question_which_cannot_be_shown_is_not_asked() -> None:
    terminal = Terminal(unexpected_prompt, closed(), FakeTerminal())
    assert choose(terminal, "retry or quit?") is None


class Mute(Voices):
    """Voices whose retry question has nowhere to be shown."""

    def askers(self, *, advance: bool) -> Askers:
        """Replace the retry terminal's output by a closed stream."""
        said = Voices.askers(self, advance=advance)
        gone = Terminal(unexpected_prompt, closed(), FakeTerminal())
        return replace(said, retry=gone)


def test_a_failed_settlement_never_claims_the_attempt_is_still_held(
    tmp_path: Path,
) -> None:
    site = lost_instance_site(tmp_path)

    def unavailable(_: str) -> None:
        message = "SECRET"
        raise RuntimeError(message)

    voices = Voices(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=unavailable)
    assert "Its release may already be saved: check" in result.detail
    assert "unexpected error in the program (RuntimeError)" in result.detail
    assert "SECRET" not in result.detail


def test_an_unshowable_retry_question_keeps_the_report(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)
    result = rent_at(site, Mute(site.bound.root), sessions=sessions(site))
    assert result.outcome is not None
    assert result.outcome.disposition is Disposition.UNRESOLVED
    assert result.delivery is not None
    assert "did not become ready" in result.detail
