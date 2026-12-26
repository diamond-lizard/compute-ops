#!/usr/bin/env python3
# Wait inside one budget for an exact Vast instance to say where it is reached.
"""Only an exact record still lacking host or port is pending; all else ends now."""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import checked_host, checked_port
from compute_ops.providers.base.provider_inventory import VerificationLevel
from compute_ops.providers.base.provider_mount_identity import IdentityResult
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.vast.checked_target import literal_target
from compute_ops.providers.vast.provider_endpoint import login_user
from compute_ops.providers.vast.reported_terms import reported_terms
from compute_ops.providers.vast.startup_record import startup_record

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_sighting import Sight
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import GuestMount, VolumeInfo
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


class Unproven:
    """Volume and guest evidence this adapter cannot give: always inconclusive."""

    def find_volume(self, _ref: ResourceId, _timeout: float) -> Inconclusive:
        """Read nothing."""
        return Inconclusive.FAILED_READ

    def verification_level(self, _volume: VolumeInfo) -> VerificationLevel:
        """Support no level."""
        return VerificationLevel.UNSUPPORTED

    def check_mount_identity(self, _v: VolumeInfo, _m: GuestMount) -> IdentityResult:
        """Prove nothing."""
        return IdentityResult.INCONCLUSIVE

    def observe(self, *_seen: object) -> Inconclusive:
        """Observe nothing."""
        return Inconclusive.FAILED_READ


def pending_target(
    client: VastClient,
    key: Path,
    instance: ResourceId,
    proof: VerifiedAccount,
    seen: Sight,
) -> SshTarget | None:
    """Return the endpoint, or None while the exact record has no host or port.

    Also None while the instance is not visible; see ``startup_record``.

    The record must be this instance's, read for the proven account; ``seen`` is
    called once it is, and only then passes on the terms the record reports. A
    field that is present must be a literal, as ``fresh_target`` requires (a text
    port is refused), and a login user that is named must be usable; any other
    flaw is refused.
    """
    record = startup_record(client, instance, proof, sighted=seen.recorded)
    if record is None:
        return None
    seen()
    seen.report(reported_terms(record))
    host, port = record.get("ssh_host"), record.get("ssh_port")
    if host is not None and port is not None:
        return literal_target(key, instance, record)
    if host is not None:
        checked_host(host)
    if port is not None:
        checked_port(port)
    login_user(record)
    return None
