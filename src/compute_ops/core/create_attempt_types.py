#!/usr/bin/env python3
# Name what a live create attempt exchanges with its provider and its caller.
"""Narrow send and lookup contracts, the single-use grant and typed outcomes."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.rejections import RetryWindow
    from compute_ops.core.state.resources import Resource, Target
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.provider_observation import (
        CompleteNegative,
        Inconclusive,
        LookupResult,
    )


class Unidentified(StrEnum):
    """The provider acknowledged the create but named no resource."""

    ACKNOWLEDGED = "acknowledged_without_id"


@dataclass(slots=True)
class DispatchGrant:
    """Memory-only authority to send one attempt, spent before anything is sent."""

    _armed: str | None = field(default=None, init=False, repr=False)

    def arm(self, attempt_id: str) -> None:
        """Grant exactly one send for this freshly recorded attempt."""
        self._armed = attempt_id

    def spend(self, attempt_id: str) -> bool:
        """Revoke every grant and report whether it covered this attempt."""
        held, self._armed = self._armed == attempt_id, None
        return held

    def revoke(self) -> None:
        """Drop any unspent grant, as when the run releases its operation."""
        self._armed = None


class CreateSend(Protocol):
    """Send the one create for an attempt; failures raise ProviderCallError."""

    def __call__(self, attempt: Attempt, /) -> ResourceId | Unidentified:
        """Return the exact created ID, or say the reply carried none."""
        ...


class AttemptLookup(Protocol):
    """Read-only label lookup reporting the target actually observed."""

    def observe(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Look one exact label up; never create, delete or retry anything."""
        ...


@dataclass(frozen=True, slots=True)
class Created:
    """The attempt's resource is recorded; ``by_lookup`` if the reply was lost."""

    resource: Resource
    by_lookup: bool


@dataclass(frozen=True, slots=True)
class Unresolved:
    """The attempt stays durably unclear; None means no lookup ever completed.

    ``attempt_id`` names the exact attempt the wait covered, so no later
    consumer can apply this observation to a different attempt.
    """

    observation: CompleteNegative | Inconclusive | None
    attempt_id: str


@dataclass(frozen=True, slots=True)
class Refused:
    """Provider evidence proved nothing was created and the attempt is closed."""

    failure: ProviderFailure


@dataclass(frozen=True, slots=True)
class RateWindow:
    """A proven rate rejection awaiting a fresh, fully rechecked continuation."""

    window: RetryWindow
    failure: ProviderFailure


type CreateOutcome = Created | Unresolved | Refused | RateWindow
