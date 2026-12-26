#!/usr/bin/env python3
# Settle an unresolved Vast creation attempt from instance or volume listings.
"""Only reads reach the provider; the account proof comes from the caller."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.settle_attempt import settle_attempt
from compute_ops.core.settlement_session import Session
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive
from compute_ops.providers.vast.create_attempt_lookup import read_vast_label
from compute_ops.providers.vast.instance_inventory import find_instance_info
from compute_ops.providers.vast.release_volumes import volume_listing
from compute_ops.providers.vast.report_inventory import report_inventory

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_types import InstanceListing
    from compute_ops.core.settle_attempt import Request
    from compute_ops.core.settlement_lookup import Observed
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER: Final = "vast"


def _identified(found: LookupResult[InstanceInfo]) -> Observed:
    """Keep only the identity of an exact match, and pass other evidence on."""
    return ExactMatch(found.value.ref) if isinstance(found, ExactMatch) else found


@dataclass(frozen=True, slots=True)
class VastLookup:
    """Label lookups on one Vast account through the contract-grade listings.

    Instance lookups traverse the complete inventory. A volume is never looked up
    by label: its names are not proven, so nothing is read and nothing decided.
    """

    client: VastClient
    provider: str = PROVIDER

    def observe(self, kind: ResourceKind, label: str) -> Observed:
        """Read the account's instances for this exact label; send nothing else."""
        if kind is ResourceKind.INSTANCE:
            return _identified(find_instance_info(self.client, label))
        return Inconclusive.INCOMPLETE_INVENTORY

    def read_label(
        self, kind: ResourceKind, native_id: str
    ) -> LookupResult[str | None]:
        """Read one candidate ID; send nothing else."""
        return read_vast_label(self.client, kind, native_id)


def vast_session(
    client: VastClient, access: StateAccess, listing: InstanceListing
) -> Session:
    """Pair the read-only lookup and listings of one client with its access."""
    return Session(access, VastLookup(client), listing, volume_listing(client))


def settle_vast_attempt(
    client: VastClient, access: StateAccess, request: Request
) -> None:
    """Settle one durable attempt; only a stored vast provider gets a session."""
    inventory = report_inventory(client, lambda _: access.verify())
    session = vast_session(client, access, inventory.list_instances)

    def resolve(provider: str) -> Session | None:
        return session if provider == PROVIDER else None

    settle_attempt(access.root, resolve, request)
