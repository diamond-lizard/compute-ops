#!/usr/bin/env python3
# Script the ID reads a lookup fake answers for an attempt's candidate.
"""A candidate is absent unless a test scripts otherwise; every read is kept."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult

type Held = LookupResult[str | None]


def _absent() -> list[Held]:
    return [CompleteNegative()]


@dataclass(slots=True)
class Candidates:
    """Answer each ID read with the next scripted state, repeating the last."""

    held: list[Held] = field(default_factory=_absent, kw_only=True)
    reads: list[tuple[ResourceKind, str]] = field(default_factory=list, kw_only=True)

    def read_label(self, kind: ResourceKind, native_id: str) -> Held:
        """Record the read and give the scripted label state."""
        self.reads.append((kind, native_id))
        return self.held[min(len(self.reads), len(self.held)) - 1]
