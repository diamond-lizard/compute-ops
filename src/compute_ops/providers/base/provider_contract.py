"""Synchronous provider operations; the core owns retry and mutation budgets."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.provider_filters import Filters, Requirement
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.provider_ledger import ChargeLedger
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_outcomes import DestroyResult
    from compute_ops.providers.base.provider_quotes import CreateRequest, Quote
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True, kw_only=True)
class Capabilities:
    """Provider-level support; neither flag proves per-resource evidence."""

    supports_volumes: bool
    supports_charge_ledger: bool


class Provider(Protocol):
    """Expose unfiltered inventory; failed calls raise ProviderCallError."""

    @property
    def name(self) -> str:
        """Return the stable provider key used in qualified IDs."""
        ...

    @property
    def display_name(self) -> str:
        """Return the provider name shown to operators."""
        ...

    @property
    def capabilities(self) -> Capabilities:
        """Describe which optional operations are supported."""
        ...

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Return fresh account evidence or a classified failure without mutation."""
        ...

    def validate_filters(self, raw: Sequence[str], *, volume_offers: bool) -> Filters:
        """Validate filters for the selected search mode without a provider call."""
        ...

    def search(
        self,
        need: Requirement,
        filters: Filters,
        *,
        limit: int,
        volume: VolumeInfo | None = None,
    ) -> Sequence[Quote]:
        """Apply volume compatibility before truncating the result."""
        ...

    def get_quote(self, handle: str, need: Requirement) -> Quote:
        """Look up one opaque handle against the requested allocation."""
        ...

    def create_instance(self, request: CreateRequest) -> ResourceId:
        """Dispatch creation using the caller's agreed request."""
        ...

    def get_instance(self, ref: ResourceId) -> LookupResult[InstanceInfo]:
        """Observe the exact provider-qualified instance."""
        ...

    def find_by_label(self, label: str) -> LookupResult[InstanceInfo]:
        """Look up a complete label without guessing on incomplete evidence."""
        ...

    def list_instances(self) -> Sequence[InstanceInfo]:
        """Return the complete unfiltered account inventory or raise."""
        ...

    def destroy_instance(self, ref: ResourceId) -> DestroyResult:
        """Send exactly one delete request; never retry inside this method."""
        ...

    def list_ssh_keys(self) -> Sequence[str]:
        """Read registered account SSH keys without altering them."""
        ...

    def charges(
        self, ref: ResourceId, kind: ResourceKind, *, start: datetime, end: datetime
    ) -> ChargeLedger:
        """Retrieve attributable charges for one resource kind and period."""
        ...
