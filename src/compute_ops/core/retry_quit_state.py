#!/usr/bin/env python3
# Bind a retry-or-quit choice to the exact cleanup that earned it.
"""A ticket is eligibility evidence only: it never spends and never consents."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempt_settlement import view
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.retry_quit_guard import require_choice
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_cleanup_lookup import Findings
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempt_settlement import Seen
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount

type Reading = tuple[Seen, Stamp]


@dataclass(frozen=True, slots=True)
class Ticket:
    """Eligibility earned by one original cleanup's final complete negative.

    It names the exact attempt, operation, full label, verified account and the
    exact local stamp at the cleanup's last read. It authorizes no spend and
    records no consent.
    """

    attempt_id: str
    op_id: str
    label: str
    account_id: str
    issued: Stamp


def issue(
    run: RentalRun, work: Cleanup, found: Findings, *, covered: bool
) -> Ticket | None:
    """Capture a ticket while the original run holds its lock and nothing is left."""
    origin, volume = work.instance, work.volume
    left = bool(volume and not volume.gone)
    left = left or bool(origin and origin.identity and not origin.gone)
    held = run.owner.activity.current == work.op_id
    clear = not (found.adopted or found.stopped or found.late or left)
    at = found.seen_at
    final = covered and held and clear and isinstance(found.seen, CompleteNegative)
    # The negative stands only if no local state moved since it was read.
    final = final and at is not None and at == local_evidence(run.owner.root).observed
    if origin is None or at is None or not final:
        return None
    return Ticket(origin.attempt_id, work.op_id, origin.label, run.proof.account_id, at)


def _read(owner: WriterLock, proof: VerifiedAccount, ticket: Ticket) -> Reading:
    """Read under a held writer and refuse any state this ticket does not name."""
    seen = view(owner.root, proof, ticket.attempt_id)
    now, attempt = local_evidence(owner.root).observed, seen.attempt
    facts = (attempt.op_id, attempt.label, proof.account_id)
    if facts != (ticket.op_id, ticket.label, ticket.account_id):
        message = "This choice was earned for a different attempt or account"
        raise StateError(message)
    if now != ticket.issued:
        message = "This choice was earned by a different cleanup state; run it again"
        raise StateError(message)
    with installation(owner.root) as tree, snapshot(tree) as db:
        require_normal(db)
        require_choice(db, attempt)
    return seen, now


def inspect(root: Path, proof: VerifiedAccount, ticket: Ticket) -> Reading:
    """Read under a nonblocking writer, held only for the read."""
    with writer(root) as owner:
        return _read(owner, proof, ticket)


def recheck(
    owner: WriterLock, proof: VerifiedAccount, ticket: Ticket, before: Reading
) -> None:
    """Require the exact attempt, installation and stamp seen before the prompt."""
    if _read(owner, proof, ticket) != before:
        message = "Local state changed while the choice was pending; run it again"
        raise StateError(message)
