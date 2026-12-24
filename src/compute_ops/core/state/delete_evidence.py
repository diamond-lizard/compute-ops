#!/usr/bin/env python3
# Classify evidence from one charged request without consulting a provider.
"""Keep provider replies separate from later observations of target presence."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.values import require_enum
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletions import Deletion


class Reply(StrEnum):
    """Sanitized adapter evidence, never a raw provider response."""

    DELETED = "deleted"
    NOT_FOUND = "not_found"
    REFUSED = "refused"
    IN_USE = "in_use"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Debit:
    """Identity of one charged try, not authorization to replay it."""

    delete_id: str
    ordinal: int


@dataclass(frozen=True, slots=True)
class DeleteReport:
    """Result for one charged request, with separate evidence for not-found."""

    reply: Reply
    listing: TargetCheck | None = None

    def __post_init__(self) -> None:
        """Only a not-found reply can be corroborated by an absence check."""
        require_enum(self.reply, Reply)
        if self.listing is not None and self.reply is not Reply.NOT_FOUND:
            message = "Only not-found accepts supplementary listing evidence"
            raise ValueError(message)


def classify(intent: Deletion, report: DeleteReport) -> str:
    """Settle no instance on a reply alone, and no not-found without absence.

    An acknowledged instance delete stays uncertain until a complete listing
    omits the instance; a volume listing cannot show that, so an acknowledged
    volume delete is confirmed.
    """
    if report.reply is Reply.DELETED:
        return "confirmed" if intent.kind is ResourceKind.VOLUME else "uncertain"
    if report.reply in (Reply.REFUSED, Reply.IN_USE):
        return "refused"
    if report.listing is not None:
        intent.check_target(report.listing)
        if report.listing.presence is Presence.ABSENT:
            return "confirmed"
    return "uncertain"


def repeat_reply(
    db: sqlite3.Connection,
    debit: Debit,
    outcome: str,
    reply: Reply,
) -> bool:
    """Recognize a repeated receipt without touching a newer target incarnation."""
    row = db.execute(
        "SELECT outcome, reason_code FROM delete_try "
        "WHERE delete_id = ? AND ordinal = ?",
        (debit.delete_id, debit.ordinal),
    ).fetchone()
    return row is not None and tuple(row) == (outcome, reply.value)
