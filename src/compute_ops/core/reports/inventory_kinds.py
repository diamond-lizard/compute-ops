#!/usr/bin/env python3
# Read one resource kind from a verified provider and vet its rows.
"""A bad or failed kind never changes what another kind of the account reported."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_results import (
    Coverage,
    Fault,
    KindResult,
    Reason,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.reports.inventory_types import InventoryBatch
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo


def vetted[T: InstanceInfo | VolumeInfo](
    name: str, batch: InventoryBatch[T]
) -> KindResult[T]:
    """Reject duplicate or foreign references; keep verified rows of any batch."""
    refs = {row.ref for row in batch.rows}
    if len(refs) != len(batch.rows) or any(ref.provider != name for ref in refs):
        return KindResult(Coverage.FAILED, fault=Fault(Reason.INVALID_ROWS))
    coverage = Coverage.COMPLETE if batch.complete else Coverage.PARTIAL
    return KindResult(coverage, batch.rows)


def unproven_unused(volumes: KindResult[VolumeInfo]) -> KindResult[VolumeInfo]:
    """Make "no users" unknown, for a key which may not be shown every instance."""
    rows = tuple(
        replace(row, attached_instances=None) if row.attached_instances == () else row
        for row in volumes.rows
    )
    return replace(volumes, rows=rows)


def read_kind[T: InstanceInfo | VolumeInfo](
    name: str, listing: Callable[[], InventoryBatch[T]] | None
) -> KindResult[T]:
    """Call one listing, classify a provider error and leave its text behind."""
    if listing is None:
        return KindResult(Coverage.UNSUPPORTED)
    try:
        batch = listing()
    except ProviderCallError as error:
        fault = Fault(Reason.PROVIDER_ERROR, error.failure.cause)
        return KindResult(Coverage.FAILED, fault=fault)
    return vetted(name, batch)
