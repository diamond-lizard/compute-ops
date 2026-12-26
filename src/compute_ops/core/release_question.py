#!/usr/bin/env python3
# Imported by compute_ops.core.settle_attempt: ask by kind, then check the answer.
"""An instance rests on listings without its label; a volume on a person's answer."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.settlement_lookup import require_negative, weigh_release
from compute_ops.core.settlement_prompt import question
from compute_ops.core.settlement_session import listed_for_release, require_shown
from compute_ops.core.volume_release import require_volumes_shown, volume_question
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.settlement_refusals import CandidateStandsError
    from compute_ops.core.settlement_session import Session
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


class Question(NamedTuple):
    """What is asked, and what the answer covers.

    ``held`` is the candidate refusal which agreeing lifts, ``shown`` the listed
    resources without a record and ``kept`` the line about a volume it keeps.
    """

    summary: str
    shown: frozenset[ResourceId]
    held: CandidateStandsError | None = None
    kept: str | None = None


def ask_about(session: Session, proof: VerifiedAccount, attempt: Attempt) -> Question:
    """Read what the release question needs; raise if nothing may be asked."""
    access = session.access
    command = access.tool.command_name
    if attempt.quote.kind is ResourceKind.VOLUME:
        return Question(*volume_question(session, proof, attempt, command))
    held = weigh_release(session.lookup, attempt, command)
    listed = listed_for_release(session, proof)
    summary, kept = question(access.root, attempt, held, command)
    if listed.text:
        summary = f"{summary}\n{listed.text}"
    return Question(summary, listed.refs, held, kept)


def require_still(
    session: Session, proof: VerifiedAccount, attempt: Attempt, asked: Question
) -> None:
    """Read again after the answer; refuse whatever the question did not cover."""
    command = session.access.tool.command_name
    if attempt.quote.kind is ResourceKind.VOLUME:
        require_volumes_shown(session, proof, attempt, command, asked.shown)
        return
    require_negative(session.lookup, attempt, command, asked.held)
    require_shown(session, proof, asked.shown)
