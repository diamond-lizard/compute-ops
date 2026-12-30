"""Current provider observations; none of these values imply local ownership."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.providers.base.endpoint_kind import EndpointKind
from compute_ops.providers.base.provider_rates import RateAvailability
from compute_ops.providers.base.provider_usage import TransferUsage
from compute_ops.providers.base.ssh_target import SshTarget

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path, PurePosixPath

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_ledger import Charge
    from compute_ops.providers.base.provider_quotes import ProviderDetails
    from compute_ops.providers.base.provider_rates import BandwidthRates, ObservedRate


class InstanceState(StrEnum):
    """Portable lifecycle states for instances."""

    PROVISIONING = "provisioning"
    STARTING = "starting"
    RUNNING = "running"
    REBOOTING = "rebooting"
    STOPPED = "stopped"
    FROZEN = "frozen"
    OFFLINE = "offline"
    FAILED = "failed"
    GONE = "gone"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True, kw_only=True)
class SshEndpoint:
    """An address and login user from the provider adapter, without credentials."""

    host: str
    port: int
    user: str
    kind: EndpointKind = EndpointKind.DIRECT
    file_transfer: bool = False

    def with_key(self, instance: ResourceId, key: Path) -> SshTarget:
        """Use this endpoint's user and the operator's explicit key together."""
        return SshTarget(instance, self.host, self.port, key, user=self.user)


@dataclass(frozen=True, slots=True, kw_only=True)
class InstanceInfo:
    """Live instance facts, not a quote or a record of terms accepted by core."""

    ref: ResourceId
    label: str | None
    state: InstanceState
    raw_state: str | None
    message: str | None
    started_at: datetime | None
    endpoint: SshEndpoint | None
    bandwidth: BandwidthRates
    extras: ProviderDetails
    compute_rate: ObservedRate = RateAvailability.UNKNOWN
    transfer_usage: TransferUsage = field(default_factory=TransferUsage)
    incidental_charges: tuple[Charge, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeInfo:
    """Live volume: unavailable attachments differ from an observed empty set."""

    ref: ResourceId
    label: str | None
    state: str | None
    size_gb: int | None
    attached_instances: tuple[ResourceId, ...] | None
    extras: ProviderDetails
    storage_rate: ObservedRate = RateAvailability.UNKNOWN
    incidental_charges: tuple[Charge, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class GuestMount:
    """Decoded guest path, source and mounted directory (``root``), untranslated."""

    path: PurePosixPath
    source: str
    root: str


class VerificationLevel(StrEnum):
    """Strongest attachment evidence the provider can reliably support."""

    UNSUPPORTED = "unsupported"
    ATTACHMENT_AND_MOUNT = "attachment_and_mount"
    EXACT_IDENTITY = "exact_identity"
