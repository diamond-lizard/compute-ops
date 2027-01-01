#!/usr/bin/env python3
# Decode unambiguous parent charge observations, not component estimates.
"""A Vast row totals whole UTC days: ``start`` and ``end`` name days it includes."""

import re
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_ledger import Charge
from compute_ops.providers.vast.vast_charge_pages import DESCRIPTION
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import whole_number_under
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.vast.vast_payloads import Record

ONE_DAY = timedelta(days=1)
_CURRENCY = re.compile(r"[A-Z]{3}")
_UNSTATED_CURRENCY = "USD"  # an assumption: real rows name none


def _day(row: Record, field: str) -> datetime:
    """Read the UTC midnight which names one day the row includes."""
    value = whole_number_under(row, field, DESCRIPTION)
    try:
        stamp = datetime.fromtimestamp(value, UTC)
    except OverflowError, OSError, ValueError:
        raise MalformedResponseError(DESCRIPTION, "invalid charge timestamp") from None
    if stamp.time() != time.min:
        raise MalformedResponseError(DESCRIPTION, "unverified charge day")
    return stamp


def _period(row: Record) -> tuple[datetime, datetime]:
    """Return the half-open period from the first to the last included day."""
    first, last = _day(row, "start"), _day(row, "end")
    if last < first:
        raise MalformedResponseError(DESCRIPTION, "reversed charge period")
    try:
        return first, last + ONE_DAY
    except OverflowError:
        raise MalformedResponseError(DESCRIPTION, "invalid charge timestamp") from None


def _record_id(row: Record) -> str | None:
    candidate = row.get("id")
    if isinstance(candidate, str) and candidate:
        return candidate
    if isinstance(candidate, int) and not isinstance(candidate, bool) and candidate > 0:
        return str(candidate)
    return None


def parent_charge(row: Record, ref: ResourceId, kind: ResourceKind) -> Charge | None:
    """Use exactly the matching parent amount; a row naming no currency is USD."""
    source = row.get("source")
    if not isinstance(source, str) or not source:
        raise MalformedResponseError(DESCRIPTION, "missing charge source")
    if source != f"{kind.value}-{ref.native_id}":
        return None
    if "type" in row and row["type"] != kind.value:
        raise MalformedResponseError(DESCRIPTION, "contradictory charge kind")
    currency = row.get("currency", _UNSTATED_CURRENCY)
    amount = exact(row.get("amount"))
    if (
        not isinstance(currency, str)
        or not _CURRENCY.fullmatch(currency)
        or amount is None
    ):
        raise MalformedResponseError(
            DESCRIPTION, "unverified charge amount or currency"
        )
    start, end = _period(row)
    return Charge(
        ref=ref,
        kind=kind,
        category="contract",
        amount=amount,
        currency=currency,
        start=start,
        end=end,
        provider_record_id=_record_id(row),
    )
