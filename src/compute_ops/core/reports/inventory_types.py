#!/usr/bin/env python3
# Name the narrow read port through which one provider supplies its inventory.
"""Complete means absence coverage only; verified rows survive an incomplete batch."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.provider_ledger import ChargeLedger, ChargeWindow
    from compute_ops.providers.base.verified_account import VerifiedAccount

type ChargeReader = Callable[[ResourceId, ResourceKind, ChargeWindow], ChargeLedger]
type InstanceListing = Callable[[], InventoryBatch[InstanceInfo]]


@dataclass(frozen=True, slots=True)
class InventoryBatch[T]:
    """Observed rows; ``complete`` says only that absence may be inferred from them."""

    rows: tuple[T, ...]
    complete: bool


@dataclass(frozen=True, slots=True)
class InventorySource:
    """One provider's read-only operations; a missing volume listing is unsupported.

    ``read_charges`` None means no proven capability to read a charge ledger.
    """

    name: str
    check_access: Callable[[], VerifiedAccount | ProviderFailure]
    list_instances: InstanceListing
    list_volumes: Callable[[], InventoryBatch[VolumeInfo]] | None = None
    read_charges: ChargeReader | None = None
