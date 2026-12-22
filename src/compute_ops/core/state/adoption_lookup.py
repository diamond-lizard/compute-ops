#!/usr/bin/env python3
# Decide which narrow path, if any, may record one live target locally.
"""A read-only classification of local conflicts, for a preview and its recheck."""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state import retention_match as rm
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Target
    from compute_ops.core.state.terms import Quote

UNKNOWN = ("creation history", "accepted prices")
INSTANCE_GAPS = ("SSH readiness", "host-key pin")


class Disposition(StrEnum):
    """How an adoption is recorded: directly, from an attempt, or by retention."""

    MANUAL = "manual"
    RESTORED_ATTEMPT = "restored_attempt"
    RETAINED_INSTANCE = "retained_instance"


@dataclass(frozen=True, slots=True)
class Candidate:
    """The one path, the attempt it settles, what is missing and its own quote."""

    disposition: Disposition
    attempt_id: str | None
    gaps: tuple[str, ...]
    quote: Quote | None = None


def require_complete_label(label: str, prefix: str) -> None:
    """Require exactly ``<prefix>_<32 hex digits>`` for a tool-created resource."""
    head, _, suffix = label.rpartition("_")
    if (
        head != prefix
        or not re.fullmatch(r"[A-Za-z0-9_]{1,31}", head)
        or not re.fullmatch(r"[0-9a-fA-F]{32}", suffix)
    ):
        message = "Manual adoption requires a complete tool label"
        raise StateError(message)


def classify(db: sqlite3.Connection, target: Target, prefix: str) -> Candidate:
    """Choose the single permitted path for this exact target, or refuse.

    Every path needs a complete label of the current tool identity: a restored
    attempt or record may come from another prefix, and an exact historical
    match alone does not license adopting it here. Retention and attempt
    settlement exist only in recovery, for restored work.
    """
    require_complete_label(target.label, prefix)
    recovering = pending_recovery(db) is not None
    instance = target.kind is ResourceKind.INSTANCE
    prior = recorded(db, target.identity, target.kind)
    if prior is not None:
        if not (recovering and instance):
            raise StateError(rm.REDUNDANT)
        gaps = rm.incomplete_gaps(db, prior, target)
        quote = accepted_terms(db, prior)
        return Candidate(Disposition.RETAINED_INSTANCE, prior.attempt_id, gaps, quote)
    key = (target.identity.provider, target.kind.value, target.label)
    same = db.execute(
        "SELECT 1 FROM resource WHERE provider = ? AND kind = ? AND label = ?", key
    ).fetchone()
    native = target.identity.native_id
    rows = db.execute(
        "SELECT a.attempt_id, a.label, a.candidate_id, o.origin_installation "
        "FROM attempt a JOIN operation o USING (op_id) WHERE a.provider = ? "
        "AND a.kind = ? AND a.status IN ('unconfirmed', 'unclear') "
        "AND (a.label = ? OR a.candidate_id = ?)",
        (*key, native),
    ).fetchall()
    if same or any(r[1] != target.label or r[2] not in (None, native) for r in rows):
        raise StateError(rm.CONFLICT)
    if not rows:
        gaps = UNKNOWN + (INSTANCE_GAPS if instance else ())
        return Candidate(Disposition.MANUAL, None, gaps)
    if not recovering or len(rows) != 1 or rows[0][3] == stamp(db).installation_id:
        raise StateError(rm.ORDINARY)
    gaps = INSTANCE_GAPS if instance else ()
    quote = read_attempt(db, rows[0][0]).quote
    return Candidate(Disposition.RESTORED_ATTEMPT, rows[0][0], gaps, quote)
