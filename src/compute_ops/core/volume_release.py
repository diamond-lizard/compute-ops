#!/usr/bin/env python3
# Judge the full volume listing before and after a volume release question.
"""A listing never proves absence: it only refuses, and a person decides the rest."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.listed_volumes import volumes_without_record
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.core.volume_match import refuse_listed, saved_candidate
from compute_ops.core.volume_prompt import describe_volume_release
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.listed_without_record import Unrecorded
    from compute_ops.core.settlement_session import Session
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount

_UNREAD: Final = "The volume listing could not be read completely"


def _read(
    session: Session,
    proof: VerifiedAccount,
    attempt: Attempt,
    command: str,
    undone: str,
) -> Unrecorded:
    """Read the listing once; refuse it, or name the volumes without a record."""
    try:
        rows = session.volumes()
    except ProviderCallError:
        console = f"{proof.provider.capitalize()} console"
        message = (
            f"{_UNREAD}, so {undone}; check your volumes in the {console}, then "
            "run it again"
        )
        raise StateError(message) from None
    refuse_listed(rows, attempt, command)
    with installation(session.access.root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        return volumes_without_record(db, proof.provider, rows)


def volume_question(
    session: Session, proof: VerifiedAccount, attempt: Attempt, command: str
) -> tuple[str, frozenset[ResourceId]]:
    """Return the release question and the volumes which it shows.

    Raises if the listing is not read completely, or forbids the release.
    """
    found = _read(session, proof, attempt, command, "nothing was asked or released")
    summary = describe_volume_release(attempt, found.text, saved_candidate(attempt))
    return summary, found.refs


def require_volumes_shown(
    session: Session,
    proof: VerifiedAccount,
    attempt: Attempt,
    command: str,
    shown: frozenset[ResourceId],
) -> None:
    """Refuse unless a fresh full listing still allows what was agreed to.

    A shown volume which is no longer listed does not matter.
    """
    found = _read(session, proof, attempt, command, "nothing was released")
    if new := found.refs - shown:
        names = ", ".join(sorted(map(qualified, new)))
        message = (
            f"The volume listing now shows {names} without a local record, which "
            "the question did not show, so nothing was released. Releasing the "
            "attempt again shows it"
        )
        raise StateError(message)
