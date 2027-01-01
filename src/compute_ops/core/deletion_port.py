#!/usr/bin/env python3
# Name the two provider operations a deletion needs, and what a send showed.
"""Presence is evidence of one kind; a send is one request and one reply."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from compute_ops.core.state.delete_evidence import Reply
    from compute_ops.core.state.deletion_types import Presence, TargetCheck
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


@dataclass(frozen=True, slots=True)
class Target:
    """One exact resource: its qualified identity and its kind."""

    identity: ResourceId
    kind: ResourceKind

    @property
    def qualified(self) -> str:
        """Return the provider-qualified ID, as an operator would type it."""
        return f"{self.identity.provider}:{self.identity.native_id}"


@dataclass(frozen=True, slots=True)
class Sent:
    """What one send showed; only the core adds a listing that corroborates it."""

    reply: Reply
    error: Exception | None = None
    listing: TargetCheck | None = None


class PresenceUnknownError(Exception):
    """Raised when the account could not say whether a target is there."""

    def __init__(self, target: Target) -> None:
        """Name the target; no further request was sent on this evidence."""
        self.target = target
        super().__init__(
            f"could not establish whether {target.kind.value} {target.qualified} "
            "is on the account; no further request was sent"
        )


class RefusedError(Exception):
    """Raised when a provider definitively refused a deletion and said no more."""

    def __init__(self, target: Target) -> None:
        """Name the target whose deletion was refused."""
        self.target = target
        super().__init__(
            f"the provider refused to delete {target.kind.value} {target.qualified}"
        )


class Observer(Protocol):
    """Read what the account says about one exact target; never mutate."""

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Return LIVE, ABSENT or UNKNOWN for exactly this target.

        ABSENT from a plain read means only that the target-specific lookup was
        empty. With ``inventory`` it must come from a complete listing of that
        kind. Anything malformed, contradictory or incomplete is UNKNOWN.
        """
        ...


class DeletionPort(Observer, Protocol):
    """An observer that can also send one deletion request."""

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Read one complete instance listing for this ID, if known, and label.

        LIVE if either is listed, ABSENT if neither is, and UNKNOWN if the
        listing fails or is incomplete.
        """
        ...

    def users(self, volume: Target, *, once: bool = False) -> tuple[ResourceId, ...]:
        """Return the instances listed as using this volume, as far as known.

        Empty when none is listed or the lists cannot be read; a failed read
        never raises. With ``once`` each read is tried a single time.
        """
        ...

    def listed_label(self, instance: ResourceId) -> str | None:
        """Return the label listed for this ID, or None; a failed read never raises."""
        ...

    def send(self, target: Target) -> Sent:
        """Send exactly one request with no retry and report its single reply."""
        ...
