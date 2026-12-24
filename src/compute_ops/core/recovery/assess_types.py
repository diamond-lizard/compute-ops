#!/usr/bin/env python3
# Define the plain input and finding of one installed-snapshot assessment.
"""Values compare by evidence, so a changed finding invalidates earlier consent."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_results import AccountInventory
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_rates import BandwidthRates, ObservedRate


class Code(StrEnum):
    """One condition affecting recovery; anything not acknowledgeable blocks."""

    UNCONFIGURED_PROVIDER = "unconfigured_provider"
    UNLISTED_PROVIDER = "unlisted_provider"
    PROVIDER_FAULT = "provider_fault"
    INCOMPLETE_INVENTORY = "incomplete_inventory"
    UNRESOLVED_CREATION = "unresolved_creation"
    UNSEEN_INSTANCE = "unseen_instance"
    ACTIVE_OPERATION = "active_operation"
    UNKNOWN_OPERATION = "unknown_operation"
    UNFINISHED_OPERATION = "unfinished_operation"
    PENDING_DELETION = "pending_deletion"
    UNRETIRED_AUTHORITY = "unretired_authority"
    INCOMPLETE_READINESS = "incomplete_readiness"
    PENDING_PIN_CHANGE = "pending_pin_change"
    UNVERIFIED_TARGET = "unverified_target"
    UNCERTAIN_OWNERSHIP = "uncertain_ownership"
    UNCLASSIFIED = "unclassified"
    DISAPPEARED = "disappeared"
    SURVIVING_TARGET = "surviving_target"
    STRANDED_VOLUME = "stranded_volume"
    UNRECORDED_RESOURCE = "unrecorded_resource"
    LATE_RESOURCE = "late_resource"
    ORPHANED_HOST_KEY = "orphaned_host_key"


ACKNOWLEDGEABLE = frozenset(
    {
        Code.DISAPPEARED,
        Code.SURVIVING_TARGET,
        Code.STRANDED_VOLUME,
        Code.UNRECORDED_RESOURCE,
        Code.LATE_RESOURCE,
        Code.ORPHANED_HOST_KEY,
    }
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Finding:
    """Evidence about one condition; None means it was not established.

    ``may_take_effect`` says an earlier delete of a live target is still possibly
    in progress. ``terms`` are accepted terms; the rates are current observations.
    """

    code: Code
    provider: str | None = None
    kind: ResourceKind | None = None
    ref: ResourceId | None = None
    attempt_id: str | None = None
    operation_id: str | None = None
    pin_name: str | None = None
    detail: str | None = None
    may_take_effect: bool = False
    label: str | None = None
    terms: Quote | None = None
    rate: ObservedRate | None = None
    bandwidth: BandwidthRates | None = None
    size_gb: int | None = None

    @classmethod
    def target(cls, code: Code, kind: ResourceKind, ref: ResourceId) -> Self:
        """Name one exact resource."""
        return cls(code=code, provider=ref.provider, kind=kind, ref=ref)


@dataclass(frozen=True, slots=True, kw_only=True)
class Installed:
    """A fresh listing of the installed snapshot and what the caller alone knows."""

    inventory: AccountInventory
    configured: frozenset[str]
    prefix: str

    @property
    def retired_volumes(self) -> frozenset[ResourceId]:
        """Name recorded fresh volumes that no automatic cleanup will remove."""
        return self.inventory.evidence.inventory.facts.retired_volumes
