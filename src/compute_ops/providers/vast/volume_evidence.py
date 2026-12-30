#!/usr/bin/env python3
# Give rental readiness its live Vast volume reads and its guest mount reads.
"""The provider is asked for a freshly proven account; the guest, under the pin.

An account read which cannot be had is a failed read, to be tried again; a proof
of another account refuses at once.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.instance_access import Access
from compute_ops.core.mount_check import observe_guest_mount
from compute_ops.core.openssh_options import HostKeyTrust
from compute_ops.core.rental_selection_key import verified_account
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_reads import slot_location
from compute_ops.providers.base.provider_failures import ProviderFailure
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.vast.volume_identity import mount_identity, volume_level
from compute_ops.providers.vast.volume_inventory import get_attached_volume_info

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.checked_evidence import PinEvidence
    from compute_ops.core.ssh_transport import SshTransport
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import (
        GuestMount,
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_mount_identity import IdentityResult
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime


@dataclass(frozen=True, slots=True)
class VolumeEvidence:
    """What Vast's two listings and the mount root say about one volume."""

    runtime: Runtime

    def find_volume(self, ref: ResourceId, _timeout: float) -> LookupResult[VolumeInfo]:
        """Verify the account, then read the volume and who uses it."""
        run = self.runtime
        proof = run.check_access()
        if isinstance(proof, ProviderFailure):
            return Inconclusive.FAILED_READ
        verified_account(run.root, lambda: proof, ref.provider)
        return get_attached_volume_info(run.client, ref)

    def verification_level(self, volume: VolumeInfo) -> VerificationLevel:
        """Declare the level a live volume supports."""
        return volume_level(volume)

    def check_mount_identity(
        self, volume: VolumeInfo, mount: GuestMount
    ) -> IdentityResult:
        """Compare the guest mount with the volume's ID."""
        return mount_identity(volume.ref, mount)


@dataclass(frozen=True, slots=True)
class GuestMounts:
    """Reads an instance's mounts, trusting only the key saved in its slot."""

    root: Path
    transport_for: Callable[[Path, HostKeyTrust], SshTransport]

    def observe(
        self, target: SshTarget, pin: PinEvidence, mount_path: str, _timeout: float
    ) -> LookupResult[GuestMount]:
        """Read the mount table once; the caller rechecks the pin afterwards."""
        with installation(self.root) as tree:
            known_hosts = slot_location(tree, pin.saved.file.target.slot)
        transport = self.transport_for(known_hosts, HostKeyTrust.PINNED)
        return observe_guest_mount(Access(transport, target), mount_path)
