#!/usr/bin/env python3
# Script the provider listing, pause and IDs behind a name choice, with make pytest.
"""Each listing answer is used once and the last one again; nothing really waits."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from recovery_report_support import live

from compute_ops.core.name_choice import NameSource
from compute_ops.core.reports.inventory_types import InventoryBatch
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import InstanceInfo


def ending(suffix: str) -> UUID:
    """Return a fresh version 4 ID which ends in these eight digits."""
    return UUID(hex=uuid4().hex[:-8] + suffix)


def shown(*labels: str, complete: bool = True) -> InventoryBatch[InstanceInfo]:
    """Return one listing of different instances carrying these names."""
    found = tuple(
        replace(live(label), ref=ResourceId("vast", str(number)))
        for number, label in enumerate(labels)
    )
    return InventoryBatch(found, complete=complete)


@dataclass
class Listed:
    """One provider's listing answers, the IDs to draw and the pauses taken."""

    answers: list[InventoryBatch[InstanceInfo] | BaseException]
    ids: list[UUID] = field(default_factory=list)
    slept: list[float] = field(default_factory=list)
    reads: int = 0

    def listing(self) -> InventoryBatch[InstanceInfo]:
        """Answer the next scripted listing."""
        answer = self.answers[min(self.reads, len(self.answers) - 1)]
        self.reads += 1
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def draw(self) -> UUID:
        """Give the next scripted ID, or a random one once none is left."""
        return self.ids.pop(0) if self.ids else uuid4()

    def source(self) -> NameSource:
        """Return this script as the port which a name choice reads."""
        return NameSource(self.listing, None, self.slept.append, self.draw)
