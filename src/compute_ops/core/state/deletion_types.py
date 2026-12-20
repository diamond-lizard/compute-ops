#!/usr/bin/env python3
# Supply verified observations and explicit consent to the deletion ledger.
"""Deletion targets are provider and kind qualified, not necessarily managed."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.values import checked_integer, require_enum, resource_key
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.transactions import Stamp


class Presence(StrEnum):
    """Account inventory evidence; a failed lookup is never absence."""

    LIVE = "live"
    ABSENT = "absent"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class NegativeLookup:
    """Fresh, complete negative label lookup after the bounded instance wait."""

    attempt_id: str
    label: str
    observed: Stamp


@dataclass(frozen=True, slots=True)
class TargetCheck:
    """One locked provider observation for an exact resource."""

    identity: ResourceId
    kind: ResourceKind
    presence: Presence
    negative: NegativeLookup | None = None
    interactive_at: Stamp | None = None

    def __post_init__(self) -> None:
        """Reject untyped kind and presence values."""
        require_enum(self.kind, ResourceKind)
        require_enum(self.presence, Presence)

    @property
    def key(self) -> tuple[str, str, str]:
        """Return the complete SQL target key."""
        return resource_key(self.identity, self.kind)


@dataclass(frozen=True, slots=True)
class DeleteBudget:
    """Limits fixed at authorization, not refreshed on restart."""

    max_tries: int
    wait_s: int

    def __post_init__(self) -> None:
        """Validate positive tries and a nonnegative interval in seconds."""
        checked_integer(self.max_tries, minimum=1)
        checked_integer(self.wait_s)


class DeleteOutcome(StrEnum):
    """The instruction's state, independent of individual request effects."""

    PENDING = "pending"
    EXHAUSTED = "exhausted"
    DELETED = "deleted"
    GONE = "gone"
    FORGOTTEN = "forgotten"
