#!/usr/bin/env python3
# Supply provider-neutral setup observations for the offline setup scenarios.
"""The fake has no credential store, provider networking or mutation methods."""

from base64 import b64encode
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_filters import Filters
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_quotes import Quote

PUBLIC_KEY = (
    "ssh-ed25519 " + b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + b"a" * 32).decode()
)


@dataclass(frozen=True, slots=True)
class SetupMarket:
    """Record neutral read operations and simulate account or search failures."""

    name: str
    owner_provider: str
    reads: list[str]
    unavailable: bool = False

    def check_access(self) -> VerifiedAccount:
        """Report independently supplied account evidence."""
        self.reads.append(f"{self.name}:owner")
        return VerifiedAccount(
            self.owner_provider, "synthetic-account", 1, sees_every_instance=True
        )

    def validate_filters(self, raw: Sequence[str], *, volume_offers: bool) -> Filters:
        """Accept only the unrestricted setup instance probe."""
        assert not raw
        assert not volume_offers
        return Filters(provider_values={})

    def search(
        self,
        need: Requirement,
        filters: Filters,
        *,
        limit: int,
        volume: VolumeInfo | None = None,
    ) -> Sequence[Quote]:
        """Record a read-only instance search or refuse marketplace access."""
        assert need.disk_gb > 0
        assert not filters.provider_values
        assert limit > 0
        assert volume is None
        self.reads.append(f"{self.name}:search")
        if self.unavailable:
            failure = ProviderFailure(FailureCause.ACCESS_DENIED)
            message = "private-marker"
            raise ProviderCallError(failure, message)
        return ()

    def list_ssh_keys(self) -> tuple[str, ...]:
        """Return the configured synthetic key with a different comment."""
        self.reads.append(f"{self.name}:keys")
        return (PUBLIC_KEY + " provider-comment",)
