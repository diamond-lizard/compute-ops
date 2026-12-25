#!/usr/bin/env python3
# Read a requested Vast contract ledger without asserting unproved coverage.
"""Keep the verified prefix after failure and never infer zero from no rows.

A whole read that holds nothing for the resource is recorded as such, which
says only what the list shows now.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_ledger import (
    ChargeLedger,
    LedgerCoverage,
    Placement,
)
from compute_ops.providers.vast.charge_observation import parent_charge
from compute_ops.providers.vast.charge_overlap import nonoverlapping_charges
from compute_ops.providers.vast.charge_scan import charge_rows
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import Charge, ChargeWindow
    from compute_ops.providers.vast.vast_client import VastClient

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _wire_seconds(stamp: datetime) -> int:
    offset = stamp - _EPOCH
    return offset.days * 86400 + offset.seconds


def _observed(
    client: VastClient, ref: ResourceId, kind: ResourceKind, window: ChargeWindow
) -> Iterator[Charge | None]:
    """Query the whole-second inclusive wire day filter, then attribute exactly.

    Yield each charge inside the window, and None for a row which gives none
    but is, or may be, this resource's: unreadable, unattributed or straddling.
    """
    since, until = _wire_seconds(window.start), _wire_seconds(window.end)
    for row in charge_rows(client, kind, since, until):
        try:
            charge = parent_charge(row, ref, kind)
        except MalformedResponseError:
            yield None
            continue
        if charge is None:
            continue
        placed = window.place(charge.start, charge.end)
        if placed is not Placement.OUTSIDE:
            yield charge if placed is Placement.INSIDE else None


def read_contract_charges(
    client: VastClient,
    ref: ResourceId,
    kind: ResourceKind,
    *,
    window: ChargeWindow,
) -> ChargeLedger:
    """Return explicitly attributable observations with conservative coverage."""
    if ref.provider != "vast" or native_number(ref.native_id) <= 0:
        message = "expected a positive Vast resource reference"
        raise ValueError(message)
    observed: list[Charge | None] = []
    failure = None
    empty_state = LedgerCoverage.UNAVAILABLE
    try:
        observed.extend(_observed(client, ref, kind, window))
    except MalformedResponseError:
        failure = "charge pagination was incomplete or contradictory"
    except VastApiError:
        failure = "a charge request failed"
        empty_state = LedgerCoverage.FAILED
    charges = nonoverlapping_charges(c for c in observed if c is not None)
    detail = failure or "attribution and complete billing coverage are not established"
    if charges:
        return ChargeLedger(
            charges=charges, coverage=LedgerCoverage.PARTIAL, detail=detail
        )
    return ChargeLedger(
        charges=(),
        coverage=empty_state,
        detail=detail,
        none_listed=failure is None and not observed,
    )
