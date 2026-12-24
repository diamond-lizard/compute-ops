#!/usr/bin/env python3
# Decide which narrow path, if any, may record one live target locally.
"""A read-only classification of local conflicts, for a preview and its recheck."""

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state import retention_match as rm
from compute_ops.core.state.adoption_past import kept_volumes, require_no_delete
from compute_ops.core.state.adoption_unresolved import (
    replaced_records,
    require_complete_label,
    restored_attempt,
)
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.kept_volume_deletes import pending_deletes
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_instances import returned_instances
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Target
    from compute_ops.core.state.returned_history import Past
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.identity import ResourceId

UNKNOWN = ("creation history", "accepted prices")
INSTANCE_GAPS = ("SSH readiness", "host-key pin")


class Disposition(StrEnum):
    """How an adoption is recorded: directly, from an attempt, or by retention."""

    MANUAL = "manual"
    RESTORED_ATTEMPT = "restored_attempt"
    RETAINED_INSTANCE = "retained_instance"
    RETURNED = "returned_instance"


@dataclass(frozen=True, slots=True)
class Candidate:
    """The one path, the attempt it settles, what is missing and its own quote."""

    disposition: Disposition
    attempt_id: str | None
    gaps: tuple[str, ...]
    quote: Quote | None = None
    past: Past | None = None
    volumes: tuple[ResourceId, ...] = ()
    replaced: tuple[str, ...] = ()
    cancelled: tuple[tuple[ResourceId, bool], ...] = ()
    unproven: bool = False  # its ID is only a released attempt's candidate


def classify(db: sqlite3.Connection, target: Target, prefix: str) -> Candidate:
    """Choose the single permitted path for this exact target, or refuse.

    Every path needs a complete label of the current tool identity: a restored
    attempt or record may come from another prefix. A recorded instance is kept
    again only if recorded as gone, none while its deletion is pending, and
    keeping ends its rental's cleanup. Retention and settlement need recovery.
    """
    require_complete_label(target.label, prefix)
    recovering = pending_recovery(db) is not None
    instance = target.kind is ResourceKind.INSTANCE
    ref = target.identity
    listed = [(ref, target.label)] if instance else []
    seen = returned_instances(db, ref.provider, listed)
    past = seen[0].past if seen else None
    prior = recorded(db, ref, target.kind)
    returned = prior is not None and past is not None
    if prior is not None and not returned:
        if not (recovering and instance):
            raise StateError(rm.REDUNDANT)
        gaps = rm.incomplete_gaps(db, prior, target)
        quote = accepted_terms(db, prior)
        return Candidate(Disposition.RETAINED_INSTANCE, prior.attempt_id, gaps, quote)
    replaced = replaced_records(db, target)
    if instance:
        require_no_delete(db, ref)
    attempt_id = restored_attempt(db, target, recovering=recovering)
    gaps = INSTANCE_GAPS if instance else ()
    if attempt_id is not None:
        if returned or replaced:
            raise StateError(rm.CONFLICT)
        quote = read_attempt(db, attempt_id).quote
        return Candidate(Disposition.RESTORED_ATTEMPT, attempt_id, gaps, quote)
    way = Disposition.RETURNED if returned else Disposition.MANUAL
    volumes = kept_volumes(db, target) if instance else ()
    unproven = bool(seen) and seen[0].candidate
    found = Candidate(way, None, UNKNOWN + gaps, past=past, unproven=unproven)
    cancelled = pending_deletes(db, volumes)
    return replace(found, volumes=volumes, replaced=replaced, cancelled=cancelled)
