#!/usr/bin/env python3
# Name what a live create attempt exchanges with its provider and its caller.
"""Narrow send and lookup contracts, the single-use grant and typed outcomes."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from compute_ops.core.original_observation import Undecided
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.rejections import RetryWindow
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.provider_observation import CompleteNegative


class Unidentified(StrEnum):
    """The provider acknowledged the create but named no resource."""

    ACKNOWLEDGED = "acknowledged_without_id"


@dataclass(frozen=True, slots=True)
class Claimed:
    """A confirmed create named this ID, which only a listing can prove."""

    native_id: str


type SendReply = ResourceId | Unidentified | Claimed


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

    def __call__(self, attempt: Attempt, /) -> SendReply:
        """Return the created ID, the ID still to be proven, or that none came."""
        ...


@dataclass(frozen=True, slots=True)
class Created:
    """The attempt's resource is recorded; ``by_lookup`` if a listing gave the ID."""

    resource: Resource
    by_lookup: bool


@dataclass(frozen=True, slots=True)
class Unresolved:
    """The attempt stays durably unclear; None means no lookup ever completed.

    ``attempt_id`` names the exact attempt the wait covered, so no later consumer
    applies it to another. ``offer_gone``: the reply said so; it rules nothing out.
    """

    observation: CompleteNegative | Undecided | None
    attempt_id: str
    offer_gone: bool = False


@dataclass(frozen=True, slots=True)
class Refused:
    """Provider evidence proved nothing was created and the attempt is closed."""

    failure: ProviderFailure


@dataclass(frozen=True, slots=True)
class RateWindow:
    """A proven rate rejection, durable and left to a caller-owned recheck."""

    window: RetryWindow
    failure: ProviderFailure


type CreateOutcome = Created | Unresolved | Refused | RateWindow
