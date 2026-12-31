#!/usr/bin/env python3
# Observe an original creation by its exact label and any candidate ID.
"""A match, a negative and every undecided answer stay distinct."""

from dataclasses import replace
from typing import TYPE_CHECKING, Protocol

from compute_ops.core.candidate_evidence import (
    CandidateReader,
    CandidateStands,
    contradicted_candidate,
    detail,
    read_candidate,
    unread_candidate,
)
from compute_ops.core.made_volume import proven_volume, requested_machine
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.provider_observation import LookupResult

type Undecided = Inconclusive | Unlabelled | CandidateStands
type Original = LookupResult[Target] | CandidateStands


class AttemptLookup(CandidateReader, Protocol):
    """Read-only label lookup reporting the target actually observed."""

    def observe(
        self, kind: ResourceKind, label: str, machine_id: int | None = None
    ) -> LookupResult[Target]:
        """Look a label up, a match only on ``machine_id`` if given; send reads."""
        ...


def _carries_label(attempt: Attempt, target: Target) -> bool:
    """Require the exact provider, kind and full label."""
    return (
        target.identity.provider == attempt.provider
        and target.kind is attempt.quote.kind
        and target.label == attempt.label
    )


def _weigh(
    attempt: Attempt,
    lookup: AttemptLookup,
    found: LookupResult[Target],
    candidate: ResourceId,
) -> Original:
    """Hold a label answer against the candidate; adopt only on the exact label."""
    kind = attempt.quote.kind
    if isinstance(found, ExactMatch):
        if found.value.identity == candidate:
            return found
        return contradicted_candidate(kind, candidate, found.value.identity)
    if isinstance(found, Inconclusive):
        return unread_candidate(kind, candidate)
    read = read_candidate(lookup, kind, candidate, attempt.label)
    if not isinstance(read, CandidateStands):
        return found
    # A new volume is only ever taken from the listing, which checks all of it.
    if read.labelled and kind is ResourceKind.INSTANCE:
        return ExactMatch(Target(candidate, kind, attempt.label))
    return replace(read, problem=read.problem + detail(found, attempt.provider))


def observe_original(root: Path, attempt: Attempt, lookup: AttemptLookup) -> Original:
    """Read once; a match for anything but this attempt proves nothing."""
    machine = requested_machine(attempt)
    try:
        found = lookup.observe(attempt.quote.kind, attempt.label, machine)
    except ProviderCallError:
        found = Inconclusive.FAILED_READ
    if isinstance(found, ExactMatch) and not _carries_label(attempt, found.value):
        found = Inconclusive.AMBIGUOUS_MATCH
    found = proven_volume(root, attempt, found)
    # Another attempt's confirmed ID no longer counts: the label alone decides.
    if attempt.candidate_id is None or attempt.candidate_claimed:
        return found
    candidate = ResourceId(attempt.provider, attempt.candidate_id)
    return _weigh(attempt, lookup, found, candidate)
