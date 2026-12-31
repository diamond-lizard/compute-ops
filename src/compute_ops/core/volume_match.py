#!/usr/bin/env python3
# Imported by compute_ops.core.volume_release: what in a listing forbids a release.
"""Only an exact name is a match; a similar one is never accepted or refused."""

from typing import TYPE_CHECKING

from compute_ops.core.candidate_evidence import CandidateStands
from compute_ops.core.settlement_match import refuse_match
from compute_ops.core.settlement_refusals import (
    CandidateStandsError,
    UnverifiedAbsenceError,
)
from compute_ops.core.state.unproven_ids import counted_id
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import Inconclusive

if TYPE_CHECKING:
    from compute_ops.core.listed_volumes import ListedVolume
    from compute_ops.core.state.attempts import Attempt


def saved_candidate(attempt: Attempt) -> ResourceId | None:
    """Name the attempt's saved unproven ID, unless another attempt claims it.

    That is its candidate, or else the ID which its create reply named.
    """
    native = counted_id(attempt)
    return None if native is None else ResourceId(attempt.provider, native)


def refuse_listed(
    rows: tuple[ListedVolume, ...], attempt: Attempt, command: str
) -> None:
    """Refuse an exact name match on any volume, or a listed candidate."""
    kind, label = ResourceKind.VOLUME, attempt.label
    matches = [row.ref for row in rows if label in row.names]
    if len(matches) > 1:
        why = Inconclusive.AMBIGUOUS_MATCH
        raise UnverifiedAbsenceError(attempt.provider, kind, label, why)
    if matches:
        refuse_match(attempt.provider, attempt, matches[0], command)
    candidate = saved_candidate(attempt)
    if candidate in {row.ref for row in rows}:
        problem = "is listed, and a listed volume cannot be dismissed"
        stands = CandidateStands(kind, candidate, problem)
        raise CandidateStandsError(stands, label, "")
