#!/usr/bin/env python3
# Script the instance listing a rental reads, and the rows it shows.
"""A rental reads the whole listing before consent and again before any create."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from report_issue_support import seen_instance

from compute_ops.core.reports.inventory_types import InventoryBatch
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_inventory import InstanceInfo
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.listed_volumes import ListedVolume

type Answer = InventoryBatch[InstanceInfo] | ProviderCallError

FAILED = ProviderCallError(ProviderFailure(FailureCause.SERVER), "unavailable")
PARTIAL: Answer = InventoryBatch((), complete=False)


@dataclass(slots=True)
class Volumes:
    """Give the same full volume listing at every read, and count the reads."""

    rows: tuple[ListedVolume, ...] = ()
    reads: int = 0

    def __call__(self) -> tuple[ListedVolume, ...]:
        """Hand back the scripted listing."""
        self.reads += 1
        return self.rows


def showing(*rows: tuple[str, str | None]) -> Answer:
    """Answer a complete listing of these native IDs and labels."""
    found = tuple(seen_instance(native, label) for native, label in rows)
    return InventoryBatch(found, complete=True)


@dataclass(slots=True)
class Listing:
    """Answer each read in turn, repeating the last, and count the reads."""

    answers: list[Answer] = field(default_factory=lambda: [showing()])
    reads: int = 0

    def __call__(self) -> InventoryBatch[InstanceInfo]:
        """Hand back the next scripted batch, or raise the scripted error."""
        answer = self.answers[min(self.reads, len(self.answers) - 1)]
        self.reads += 1
        if isinstance(answer, ProviderCallError):
            raise answer
        return answer
