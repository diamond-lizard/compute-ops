#!/usr/bin/env python3
# Turn a provider's label and candidate reads into a refusal or a verified negative.
"""Only a complete negative with no standing candidate supports a release."""

from typing import TYPE_CHECKING, Protocol, assert_never

from compute_ops.core.candidate_evidence import CandidateReader
from compute_ops.core.settlement_match import refuse_match, weigh_candidate
from compute_ops.core.settlement_refusals import UnverifiedAbsenceError
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)

if TYPE_CHECKING:
    from compute_ops.core.settlement_refusals import CandidateStandsError
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult

type Observed = LookupResult[ResourceId]


class Lookup(CandidateReader, Protocol):
    """A read-only label lookup for one account, built by the provider's owner."""

    @property
    def provider(self) -> str:
        """Name the provider whose labels this lookup reads."""
        ...

    def observe(self, kind: ResourceKind, label: str) -> Observed:
        """Look one exact label up; never create, delete or retry anything."""
        ...


def weigh_release(
    lookup: Lookup, attempt: Attempt, command: str
) -> CandidateStandsError | None:
    """Return None for a verified negative, or the refusal an operator may lift.

    That refusal is returned, not raised: the listing is complete without the
    label, and only a candidate not shown with it stands. Raises LiveMatchError
    for an exact match, CandidateStandsError for a labelled, contradicted or
    otherwise unsettled candidate and UnverifiedAbsenceError for any ambiguous,
    incomplete, unlabelled or failed observation.
    """
    kind, label = attempt.quote.kind, attempt.label
    found = lookup.observe(kind, label)
    if isinstance(found, ExactMatch):
        refuse_match(lookup.provider, attempt, found.value, command)
    if refusal := weigh_candidate(lookup, attempt, found, command):
        return refusal
    if isinstance(found, CompleteNegative):
        return None
    if isinstance(found, Inconclusive | Unlabelled):
        raise UnverifiedAbsenceError(lookup.provider, kind, label, found)
    assert_never(found)


def require_negative(
    lookup: Lookup,
    attempt: Attempt,
    command: str,
    shown: CandidateStandsError | None = None,
) -> None:
    """Return only if no resource carries the label and no unshown candidate stands.

    An answer covers exactly the candidate state in ``shown``, or none.
    """
    refusal = weigh_release(lookup, attempt, command)
    if refusal and (shown is None or refusal.stands != shown.stands):
        raise refusal
