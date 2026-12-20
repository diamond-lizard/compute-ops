#!/usr/bin/env python3
# Read a requested Vast contract ledger without asserting unproved coverage.
"""Keep the verified prefix after failure and never infer zero from no rows."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage
from compute_ops.providers.vast.charge_observation import parent_charge
from compute_ops.providers.vast.charge_overlap import nonoverlapping_charges
from compute_ops.providers.vast.charge_scan import charge_rows
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import Charge
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _wire_seconds(stamp: datetime) -> int:
    offset = stamp - _EPOCH
    return offset.days * 86400 + offset.seconds


def _parse(row: Record, ref: ResourceId, kind: ResourceKind) -> Charge | None:
    try:
        return parent_charge(row, ref, kind)
    except MalformedResponseError:
        return None


def _observed(
    client: VastClient,
    ref: ResourceId,
    kind: ResourceKind,
    start: datetime,
    end: datetime,
) -> Iterator[Charge]:
    for row in charge_rows(client, kind, _wire_seconds(start), _wire_seconds(end)):
        charge = _parse(row, ref, kind)
        if charge is not None and start <= charge.start <= charge.end <= end:
            yield charge


def read_contract_charges(
    client: VastClient,
    ref: ResourceId,
    kind: ResourceKind,
    *,
    start: datetime,
    end: datetime,
) -> ChargeLedger:
    """Return explicitly attributable observations with conservative coverage."""
    if ref.provider != "vast" or native_number(ref.native_id) <= 0:
        message = "expected a positive Vast resource reference"
        raise ValueError(message)
    if start.utcoffset() is None or end.utcoffset() is None:
        message = "charge bounds must include a timezone"
        raise ValueError(message)
    start, end = start.astimezone(UTC), end.astimezone(UTC)
    if start > end:
        message = "charge bounds are reversed"
        raise ValueError(message)
    observed: list[Charge] = []
    failure = None
    empty_state = LedgerCoverage.UNAVAILABLE
    try:
        observed.extend(_observed(client, ref, kind, start, end))
    except MalformedResponseError:
        failure = "charge pagination was incomplete or contradictory"
    except VastApiError:
        failure = "a charge request failed"
        empty_state = LedgerCoverage.FAILED
    charges = nonoverlapping_charges(observed)
    detail = failure or "attribution and complete billing coverage are not established"
    if charges:
        return ChargeLedger(
            charges=charges, coverage=LedgerCoverage.PARTIAL, detail=detail
        )
    return ChargeLedger(charges=(), coverage=empty_state, detail=detail)
