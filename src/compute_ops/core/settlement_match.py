#!/usr/bin/env python3
# Imported by compute_ops.core.settlement_lookup to judge what a read returned.
"""A resource carrying the label is never released, adopted or destroyed here."""

from dataclasses import replace
from typing import TYPE_CHECKING, NoReturn

from compute_ops.core.candidate_evidence import (
    CandidateStands,
    contradicted_candidate,
    detail,
    read_candidate,
)
from compute_ops.core.settlement_refusals import CandidateStandsError, LiveMatchError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Unlabelled,
)

if TYPE_CHECKING:
    from compute_ops.core.candidate_evidence import CandidateReader
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.provider_observation import LookupResult


def _next_step(found: ResourceId, kind: ResourceKind, home: str, command: str) -> str:
    """Offer removal only for a match on the attempt's own provider."""
    if found.provider != home:
        return f"it belongs to {found.provider}; check it in that provider's console"
    target = f"{found.provider}:{found.native_id}"
    return f"to remove it deliberately run `{command} destroy-{kind.value} {target}`"


def weigh_candidate(
    reader: CandidateReader,
    attempt: Attempt,
    found: LookupResult[ResourceId],
    command: str,
) -> CandidateStandsError | None:
    """Read a counted candidate; return the refusal only dismissal can lift."""
    kind, label = attempt.quote.kind, attempt.label
    native = None if attempt.candidate_claimed else attempt.candidate_id
    if native is None:
        return None
    candidate = ResourceId(attempt.provider, native)
    read = read_candidate(reader, kind, candidate, label)
    if not isinstance(read, CandidateStands):
        return None
    # The candidate alone being unlabelled does not leave the listing open.
    alone = found == Unlabelled((native,))
    if alone and read.unreadable:
        read = replace(read, problem="is listed with no label, but could not be read")
    # A volume listing never proves absence, so no volume candidate is dismissed.
    volume = kind is ResourceKind.VOLUME
    dismiss = (
        "" if volume else f"{command} forget --rental-attempt {attempt.attempt_id}"
    )
    named = detail(found, attempt.provider)
    refusal = CandidateStandsError(read, label, named, dismiss)
    complete = alone or isinstance(found, CompleteNegative)
    if volume or read.labelled or not complete:
        raise refusal
    return refusal


def refuse_match(
    home: str, attempt: Attempt, found: ResourceId, command: str
) -> NoReturn:
    """Refuse a label match, naming both IDs when a counted candidate is another."""
    kind, label, native = attempt.quote.kind, attempt.label, attempt.candidate_id
    if native is not None and not attempt.candidate_claimed:
        candidate = ResourceId(attempt.provider, native)
        if found != candidate:
            stands = contradicted_candidate(kind, candidate, found)
            raise CandidateStandsError(stands, label, "")
    step = _next_step(found, kind, home, command)
    raise LiveMatchError(found, kind, label, step)
