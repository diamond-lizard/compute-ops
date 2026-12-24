#!/usr/bin/env python3
# Weigh the unproven ID that a damaged reply or a conflict left on an attempt.
"""Only an absent candidate lets a negative stand; anything else is reported."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from compute_ops.core.instance_names import qualified
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


class CandidateReader(Protocol):
    """Read one resource by ID; never create, delete or retry anything."""

    def read_label(
        self, kind: ResourceKind, native_id: str
    ) -> LookupResult[str | None]:
        """Give a live resource's label or None, its absence, or why unknown."""
        ...


@dataclass(frozen=True, slots=True)
class CandidateStands:
    """A candidate that stops both a release and a complete negative.

    ``labelled`` says a read showed it live with the attempt's exact label,
    ``contradicted`` that another resource carries that label, ``unread`` that
    the candidate was not read at all and ``unreadable`` that its read failed.
    """

    kind: ResourceKind
    candidate: ResourceId
    problem: str
    labelled: bool = False
    contradicted: bool = False
    unread: bool = False
    unreadable: bool = False

    def describe(self) -> str:
        """Name the candidate and its label state, never the label it reports."""
        name = f"{self.kind.value} {qualified(self.candidate)}"
        return f"unproven candidate {name} {self.problem}"


def contradicted_candidate(
    kind: ResourceKind, candidate: ResourceId, found: ResourceId
) -> CandidateStands:
    """Name both IDs when the label is carried by another than the candidate."""
    other = f"{kind.value} {qualified(found)}"
    problem = f"is not {other}, which carries the label; neither was adopted"
    return CandidateStands(kind, candidate, problem, contradicted=True)


def unread_candidate(kind: ResourceKind, candidate: ResourceId) -> CandidateStands:
    """Name a stored candidate that an undecided listing left unread."""
    problem = "was not read, because the label listing decided nothing"
    return CandidateStands(kind, candidate, problem, unread=True)


def read_candidate(
    reader: CandidateReader, kind: ResourceKind, candidate: ResourceId, label: str
) -> CompleteNegative | CandidateStands:
    """Read the candidate once; only its absence returns a negative."""
    try:
        seen = reader.read_label(kind, candidate.native_id)
    except ProviderCallError:
        seen = Inconclusive.FAILED_READ
    if isinstance(seen, CompleteNegative):
        return seen
    labelled = unreadable = False
    if not isinstance(seen, ExactMatch):
        problem, unreadable = "could not be read, so its label is unknown", True
    elif seen.value is None:
        problem = "is live with no label"
    elif seen.value != label:
        problem = "is live with a different label"
    else:
        problem, labelled = "is live with this attempt's label", True
    return CandidateStands(kind, candidate, problem, labelled, unreadable=unreadable)


def detail(seen: object, provider: str) -> str:
    """Add what an undecided observation names, or nothing."""
    if isinstance(seen, CandidateStands):
        return f"; {seen.describe()}"
    if isinstance(seen, Unlabelled):
        return f"; {seen.describe(provider)}"
    return ""
