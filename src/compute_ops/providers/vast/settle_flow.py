#!/usr/bin/env python3
# Settle an unresolved Vast creation attempt from complete label listings.
"""Only reads reach the provider; the account proof comes from the caller."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.settle_attempt import settle_attempt
from compute_ops.core.settlement_session import Session
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.vast.create_attempt_lookup import read_vast_label
from compute_ops.providers.vast.instance_inventory import find_instance_info
from compute_ops.providers.vast.report_inventory import report_inventory
from compute_ops.providers.vast.volume_inventory import find_volume_info

if TYPE_CHECKING:
    from compute_ops.core.settle_attempt import Request
    from compute_ops.core.settlement_lookup import Observed
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER: Final = "vast"


def _identified(found: LookupResult[InstanceInfo | VolumeInfo]) -> Observed:
    """Keep only the identity of an exact match, and pass other evidence on."""
    return ExactMatch(found.value.ref) if isinstance(found, ExactMatch) else found


@dataclass(frozen=True, slots=True)
class VastLookup:
    """Label lookups on one Vast account through the contract-grade listings.

    Vast volume listings cannot establish a negative, so a volume lookup never
    returns one; instance lookups traverse the complete inventory.
    """

    client: VastClient
    provider: str = PROVIDER

    def observe(self, kind: ResourceKind, label: str) -> Observed:
        """Read the account's listing for this exact label; send nothing else."""
        if kind is ResourceKind.INSTANCE:
            return _identified(find_instance_info(self.client, label))
        return _identified(find_volume_info(self.client, label))

    def read_label(
        self, kind: ResourceKind, native_id: str
    ) -> LookupResult[str | None]:
        """Read one candidate ID; send nothing else."""
        return read_vast_label(self.client, kind, native_id)


def settle_vast_attempt(
    client: VastClient, access: StateAccess, request: Request
) -> None:
    """Settle one durable attempt; only a stored vast provider gets a session."""
    inventory = report_inventory(client, lambda _: access.verify())
    session = Session(access, VastLookup(client), inventory.list_instances)

    def resolve(provider: str) -> Session | None:
        return session if provider == PROVIDER else None

    settle_attempt(access.root, resolve, request)
