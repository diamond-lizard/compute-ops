#!/usr/bin/env python3
# Script a provider account for the lifecycle sequences; nothing leaves the process.
"""Resources and their delayed visibility, and a bound on how often it is asked."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)

if TYPE_CHECKING:
    from model_ledger import Key, Ledger

    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult

# Far above what one example of generated steps can need.
CALLS = 5000


@dataclass(slots=True)
class World:
    """What the account really holds; hidden resources are in no listing yet."""

    ledger: Ledger
    live: dict[Key, str] = field(default_factory=dict)
    hidden: list[Key] = field(default_factory=list)
    attached: dict[Key, Key] = field(default_factory=dict)
    serial: int = 100
    replied: set[Key] = field(default_factory=set)
    calls: int = 0

    def tick(self) -> None:
        """Bound a product loop which keeps asking the account."""
        self.calls += 1
        if self.calls > CALLS:
            message = "runaway provider calls"
            raise AssertionError(message)

    def make(self, kind: ResourceKind, label: str, *, hidden: bool = False) -> Key:
        """Create a resource under an ID which was never used before."""
        self.serial += 1
        key = (kind.value, str(self.serial))
        self.live[key] = label
        if hidden:
            self.hidden.append(key)
        return key

    def visible(self) -> list[Key]:
        """List what the provider shows, in creation order."""
        return [key for key in self.live if key not in self.hidden]

    def named(self, kind: ResourceKind, label: str) -> Key | None:
        """Find the shown resource of this kind which carries the label."""
        keys = (k for k in self.visible() if k[0] == kind.value)
        return next((k for k in keys if self.live[k] == label), None)

    def look(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Answer a label lookup; a shown match ends the uncertainty."""
        self.tick()
        key = self.named(kind, label)
        if key is None:
            return CompleteNegative()
        self.ledger.uncertain.discard(label)
        return ExactMatch(Target(ResourceId("vast", key[1]), kind, label))
