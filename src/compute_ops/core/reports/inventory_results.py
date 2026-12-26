#!/usr/bin/env python3
# Describe what each provider and resource kind contributed to one inventory.
"""Faults carry only a classified reason, never provider text or credentials."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_types import InventorySource
    from compute_ops.core.state.release_evidence import ReleasedLabel
    from compute_ops.core.state.snapshots import ReportEvidence
    from compute_ops.providers.base.provider_failures import (
        FailureCause,
        ProviderFailure,
    )
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.verified_account import VerifiedAccount


class Reason(StrEnum):
    """Why a provider or one of its kinds contributed no usable listing."""

    UNAVAILABLE = "unavailable"
    ACCOUNT_UNVERIFIED = "account_unverified"
    WRONG_PROVIDER = "wrong_provider"
    ACCOUNT_MISMATCH = "account_mismatch"
    PROVIDER_ERROR = "provider_error"
    INVALID_ROWS = "invalid_rows"


class Coverage(StrEnum):
    """Whether rows may support absence, support only presence, or are missing."""

    COMPLETE = "complete"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Fault:
    """A sanitized, classified reason, with the provider's failure cause if any."""

    reason: Reason
    cause: FailureCause | None = None


@dataclass(frozen=True, slots=True)
class KindResult[T]:
    """Verified rows of one kind; a failed kind publishes none."""

    coverage: Coverage
    rows: tuple[T, ...] = ()
    fault: Fault | None = None


@dataclass(frozen=True, slots=True)
class Unavailable:
    """Evidence that a provider's source could not be composed for this run."""

    name: str
    failure: ProviderFailure


type Scope = InventorySource | Unavailable


@dataclass(frozen=True, slots=True)
class ProviderInventory:
    """One provider's account proof, binding state and per-kind results."""

    name: str
    account: VerifiedAccount | None
    bound: bool
    fault: Fault | None
    instances: KindResult[InstanceInfo]
    volumes: KindResult[VolumeInfo]


@dataclass(frozen=True, slots=True)
class AccountInventory:
    """Providers listed against one bracketed local evidence value.

    ``releases`` holds the releases matching exactly the labels that were listed.
    """

    evidence: ReportEvidence
    providers: tuple[ProviderInventory, ...]
    releases: tuple[ReleasedLabel, ...]

    def unsighted(self) -> tuple[str, ...]:
        """Name the verified providers whose key was not shown to see everything."""
        return tuple(
            p.name
            for p in self.providers
            if p.account is not None and not p.account.sees_every_instance
        )
