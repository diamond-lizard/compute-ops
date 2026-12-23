#!/usr/bin/env python3
# Turn a provider's label and candidate reads into a refusal or a verified negative.
"""Only a complete negative with no standing candidate supports a release."""

from typing import TYPE_CHECKING, NoReturn, Protocol, assert_never

from compute_ops.core.candidate_evidence import (
    CandidateReader,
    CandidateStands,
    contradicted_candidate,
    detail,
    read_candidate,
)
from compute_ops.core.settlement_refusals import (
    CandidateStandsError,
    LiveMatchError,
    UnverifiedAbsenceError,
)
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceKind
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


def _next_step(found: ResourceId, kind: ResourceKind, home: str, command: str) -> str:
    """Offer removal only for a match on the attempt's own provider."""
    if found.provider != home:
        return f"it belongs to {found.provider}; check it in that provider's console"
    target = f"{found.provider}:{found.native_id}"
    return f"to remove it deliberately run `{command} destroy-{kind.value} {target}`"


def _refuse_match(
    lookup: Lookup, attempt: Attempt, found: ResourceId, command: str
) -> NoReturn:
    """Refuse a label match, naming both IDs when the candidate is another one."""
    kind, label, native = attempt.quote.kind, attempt.label, attempt.candidate_id
    if native is not None and found != ResourceId(attempt.provider, native):
        candidate = ResourceId(attempt.provider, native)
        stands = contradicted_candidate(kind, candidate, found)
        raise CandidateStandsError(stands, label, "")
    step = _next_step(found, kind, lookup.provider, command)
    raise LiveMatchError(found, kind, label, step)


def require_negative(lookup: Lookup, attempt: Attempt, command: str) -> None:
    """Return only if no resource carries the label and no candidate stands.

    Raises LiveMatchError for an exact match, CandidateStandsError for a live,
    unreadable or contradicted candidate and UnverifiedAbsenceError for any
    ambiguous, incomplete, unlabelled or failed observation.
    """
    kind, label = attempt.quote.kind, attempt.label
    found = lookup.observe(kind, label)
    if isinstance(found, ExactMatch):
        _refuse_match(lookup, attempt, found.value, command)
    if attempt.candidate_id is not None:
        candidate = ResourceId(attempt.provider, attempt.candidate_id)
        read = read_candidate(lookup, kind, candidate, label)
        if isinstance(read, CandidateStands):
            named = detail(found, lookup.provider)
            raise CandidateStandsError(read, label, named)
    if isinstance(found, CompleteNegative):
        return
    if isinstance(found, Inconclusive | Unlabelled):
        raise UnverifiedAbsenceError(lookup.provider, kind, label, found)
    assert_never(found)
