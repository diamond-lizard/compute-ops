"""Volume-specific extension of the provider contract."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.providers.base.marketplace import VolumeMarketplace
from compute_ops.providers.base.provider_contract import Provider

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import (
        GuestMount,
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_mount_identity import IdentityResult
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_outcomes import DestroyResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote


class VolumeProvider(Provider, VolumeMarketplace, Protocol):
    """Optional volume operations; support and verification must precede spending."""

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

    def find_volume_by_label(self, label: str) -> LookupResult[VolumeInfo]:
        """Look one name up; unnamed volumes do not hide one match, nor show absence."""
        ...

    def list_volumes(self) -> Sequence[VolumeInfo]:
        """Return the complete unfiltered volume inventory or raise."""
        ...

    def destroy_volume(self, ref: ResourceId) -> DestroyResult:
        """Send exactly one volume delete request without retry."""
        ...
