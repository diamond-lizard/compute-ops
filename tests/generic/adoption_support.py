#!/usr/bin/env python3
# Script a read-only provider port for manual adoption tests.
"""A behavioural fake: every read is remembered, and nothing can be changed."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.adoption_types import Exposure
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.providers.base.provider_observation import LookupResult

LABEL = "compute_ops_" + "a" * 32


@dataclass(slots=True)
class FakePort:
    """The account's labels by kind and native ID, and a record of what was read."""

    live: dict[tuple[ResourceKind, str], str] = field(default_factory=dict)
    provider: str = "vast"
    rates: dict[tuple[ResourceKind, str], Decimal] = field(default_factory=dict)
    broken: Inconclusive | None = None
    calls: list[str] = field(default_factory=list)
    sizes: dict[tuple[ResourceKind, str], int] = field(default_factory=dict)

    def find(self, kind: ResourceKind, native_id: str) -> LookupResult[Target]:
        """Read one ID, reporting the label it carries."""
        self.calls.append("find")
        found = self.live.get((kind, native_id))
        if self.broken is not None:
            return self.broken
        if found is None:
            return CompleteNegative()
        return ExactMatch(Target(ResourceId(self.provider, native_id), kind, found))

    def find_label(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Look one exact label up across every resource of the kind."""
        self.calls.append("find_label")
        ids = [i for (k, i), name in self.live.items() if k is kind and name == label]
        if self.broken is not None:
            return self.broken
        if len(ids) > 1:
            return Inconclusive.AMBIGUOUS_MATCH
        if not ids:
            return CompleteNegative()
        return ExactMatch(Target(ResourceId(self.provider, ids[0]), kind, label))

    def exposure(self, kind: ResourceKind, native_id: str) -> Exposure:
        """Report the rate and listed size shown for this resource, or none."""
        self.calls.append("exposure")
        rate = self.rates.get((kind, native_id))
        size = self.sizes.get((kind, native_id))
        return Exposure(rate, None if rate is None else "USD", size)
