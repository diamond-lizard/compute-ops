#!/usr/bin/env python3
# Read a requested Vast contract ledger without asserting unproved coverage.
"""Keep the verified prefix after failure and never infer zero from no rows.

Vast totals whole UTC days, so the counted period runs from the day holding the
window start through the report day. A whole read that holds nothing for the
resource is recorded as such, which says only what the list shows now.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_ledger import (
    ChargeLedger,
    ChargeWindow,
    LedgerCoverage,
    Placement,
)
from compute_ops.providers.vast.charge_observation import ONE_DAY, parent_charge
from compute_ops.providers.vast.charge_overlap import nonoverlapping_charges
from compute_ops.providers.vast.charge_scan import charge_rows
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import Charge
    from compute_ops.providers.vast.vast_client import VastClient


def _counted_days(window: ChargeWindow) -> ChargeWindow:
    """Widen a UTC window to the whole days from its start through its end."""
    first, last = (
        stamp.replace(hour=0, minute=0, second=0, microsecond=0)
        for stamp in (window.start, window.end)
    )
    return ChargeWindow(start=first, end=last + ONE_DAY)


def _observed(
    client: VastClient, ref: ResourceId, kind: ResourceKind, days: ChargeWindow
) -> Iterator[Charge | None]:
    """Query the inclusive wire day filter, then attribute exactly.

    Yield each charge of the counted days, and None for a row which gives none
    but is, or may be, this resource's: unreadable, unattributed or not within
    the days asked for.
    """
    since, until = days.start, days.end - ONE_DAY
    for row in charge_rows(
        client, kind, int(since.timestamp()), int(until.timestamp())
    ):
        try:
            charge = parent_charge(row, ref, kind)
        except MalformedResponseError:
            yield None
            continue
        if charge is not None:
            placed = days.place(charge.start, charge.end)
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
    days = _counted_days(window)
    observed: list[Charge | None] = []
    failure = None
    empty_state = LedgerCoverage.UNAVAILABLE
    try:
        observed.extend(_observed(client, ref, kind, days))
    except MalformedResponseError:
        failure = "charge pagination was incomplete or contradictory"
    except VastApiError:
        failure = "a charge request failed"
        empty_state = LedgerCoverage.FAILED
    charges = nonoverlapping_charges(c for c in observed if c is not None)
    return ChargeLedger(
        charges=charges,
        coverage=LedgerCoverage.PARTIAL if charges else empty_state,
        detail=failure or "attribution and complete coverage are not established",
        covered=days if failure is None else None,
        none_listed=failure is None and not observed,
        counted=days,
    )
