"""Volume-specific extension of the provider contract."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.providers.base.provider_contract import Provider

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_filters import Filters
    from compute_ops.providers.base.provider_inventory import (
        GuestMount,
        IdentityResult,
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_outcomes import DestroyResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote


class VolumeProvider(Provider, Protocol):
    """Optional volume operations; support and verification must precede spending."""

    def search_volume_offers(
        self, filters: Filters, size_gb: int, *, limit: int
    ) -> Sequence[VolumeQuote]:
        """List capacity quotes for the requested allocation."""
        ...

    def quote_volume(
        self, quote: Quote, size_gb: int, offer: str | None = None
    ) -> VolumeQuote:
        """Validate a compatible capacity offer against the instance quote."""
        ...

    def volume_fits(self, volume: VolumeInfo, quote: Quote) -> bool:
        """Evaluate compatibility using the provider's own placement rules."""
        ...

    def verification_level(self, volume: VolumeInfo | VolumeQuote) -> VerificationLevel:
        """Declare the verification level before any spend."""
        ...

    def check_mount_identity(
        self, volume: VolumeInfo, mount: GuestMount
    ) -> IdentityResult:
        """Compare guest evidence with the actual volume identity."""
        ...

    def create_volume(self, quote: VolumeQuote, label: str) -> ResourceId:
        """Dispatch creation from the accepted volume quote."""
        ...

    def get_volume(self, ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Observe the exact provider-qualified volume."""
        ...

    def find_volume_by_label(self, label: str) -> LookupResult[VolumeInfo]:
        """Look up a volume label without treating unavailable names as absence."""
        ...

    def list_volumes(self) -> Sequence[VolumeInfo]:
        """Return the complete unfiltered volume inventory or raise."""
        ...

    def destroy_volume(self, ref: ResourceId) -> DestroyResult:
        """Send exactly one volume delete request without retry."""
        ...
