#!/usr/bin/env python3
# Report what a later rent's recheck of earlier rentals did, found and still blocks.
"""Plain values only; none grants authority to create, delete or reconnect."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from compute_ops.core.rental_repair_pin import PinRepair, Repair

if TYPE_CHECKING:
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_resource_report import ResourceReport
    from compute_ops.core.state.release_evidence import Release
    from compute_ops.providers.base.identity import ResourceId, ResourceKind

NO_REPAIR: Final = Repair(PinRepair.NONE)


class Rechecked(StrEnum):
    """What a later label read showed for one original, unresolved attempt."""

    ADOPTED = "adopted"
    ABSENT = "absent"
    UNDECIDED = "undecided"


@dataclass(frozen=True, slots=True)
class Seen:
    """An original creation, by kind and exact label, and what its recheck found."""

    kind: ResourceKind
    label: str
    outcome: Rechecked
    named: str = ""


@dataclass(frozen=True, slots=True)
class Handled:
    """What one original rental's recheck did, found and left behind.

    ``unresolved``: an original creation or its pin evidence is still unknown.
    ``outstanding``: durable cleanup or exposure remains; adoption by cleanup is
    in ``cleanup`` and, like any adoption, stops this run.
    """

    op_id: str
    rechecks: tuple[Seen, ...] = ()
    pin: Repair = NO_REPAIR
    completed: bool = False
    cleanup: CleanupResult | None = None
    skipped: str | None = None
    unresolved: bool = False
    outstanding: bool = False
    resources: tuple[ResourceReport, ...] = ()
    standing: str = ""  # said instead of how to delete ``resources``

    @property
    def adopted(self) -> bool:
        """Report whether this run recorded an original resource it just found."""
        found = any(seen.outcome is Rechecked.ADOPTED for seen in self.rechecks)
        return found or (self.cleanup is not None and bool(self.cleanup.adopted))


@dataclass(frozen=True, slots=True)
class Late:
    """A released label whose resource now exists: reported, never acted on."""

    kind: ResourceKind
    label: str
    found: ResourceId
    release: Release


@dataclass(frozen=True, slots=True)
class Recovery:
    """The whole pass; ``unchecked`` counts released labels not read conclusively."""

    handled: tuple[Handled, ...] = ()
    late: tuple[Late, ...] = ()
    unchecked: int = 0
    restoring: bool = False

    @property
    def adopted(self) -> bool:
        """Report whether any original resource was adopted this run."""
        return any(item.adopted for item in self.handled)

    @property
    def unresolved(self) -> bool:
        """Report whether any original creation or pin evidence is unknown."""
        return any(item.unresolved for item in self.handled)

    @property
    def outstanding(self) -> bool:
        """Report whether any durable cleanup or exposure still needs attention."""
        return any(item.outstanding for item in self.handled)
