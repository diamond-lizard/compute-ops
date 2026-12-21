#!/usr/bin/env python3
# Read one Vast account's instances and volumes for account-wide reports.
"""Adapt the borrowed client's reads to the report inventory port.

Instances come from one complete traversal, so their batch covers absence. A
volume listing cannot show absence, so its rows are positive evidence only. The
proof comes from the injected verifier through the same client, and a failed
read leaves as a classified error that carries no word the wire supplied.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_types import InventoryBatch, InventorySource
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.instance_inventory import list_instance_info
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.volume_inventory import list_volume_info

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER = "vast"


def _call_error(error: VastApiError) -> ProviderCallError:
    """Keep the classification and drop every word the wire supplied."""
    failure = error.provider_failure
    return ProviderCallError(failure, f"the provider call failed ({failure.cause})")


@dataclass(frozen=True, slots=True)
class _Reads:
    """The borrowed client and the verifier that must prove it."""

    client: VastClient
    verify: AccountVerifier

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Ask the injected verifier through this very client; no default proof."""
        try:
            proof = self.verify(self.client)
        except VastApiError as error:
            return error.provider_failure
        if proof is None:
            return ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE)
        return proof

    def list_instances(self) -> InventoryBatch[InstanceInfo]:
        """Return rows only after the complete, duplicate-free traversal."""
        try:
            rows = list_instance_info(self.client)
        except VastApiError as error:
            raise _call_error(error) from None
        return InventoryBatch(tuple(rows), complete=True)

    def list_volumes(self) -> InventoryBatch[VolumeInfo]:
        """Return the visible volumes as positive evidence, never as coverage."""
        try:
            rows = list_volume_info(self.client)
        except VastApiError as error:
            raise _call_error(error) from None
        return InventoryBatch(tuple(rows), complete=False)


def report_inventory(client: VastClient, verify: AccountVerifier) -> InventorySource:
    """Compose the read port over one borrowed client and its account verifier."""
    reads = _Reads(client, verify)
    return InventorySource(
        name=PROVIDER,
        check_access=reads.check_access,
        list_instances=reads.list_instances,
        list_volumes=reads.list_volumes,
    )
