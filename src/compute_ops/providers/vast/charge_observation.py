#!/usr/bin/env python3
# Decode unambiguous parent charge observations, not component estimates.
"""A daily posting timestamp is recorded verbatim, not treated as usage duration."""

import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_ledger import Charge
from compute_ops.providers.vast.vast_charge_pages import DESCRIPTION
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import whole_number_under
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.vast.vast_payloads import Record

_CURRENCY = re.compile(r"[A-Z]{3}")


def _timestamp(row: Record, field: str) -> datetime:
    value = whole_number_under(row, field, DESCRIPTION)
    try:
        return datetime.fromtimestamp(value, UTC)
    except OverflowError, OSError, ValueError:
        raise MalformedResponseError(DESCRIPTION, "invalid charge timestamp") from None


def _record_id(row: Record) -> str | None:
    candidate = row.get("id")
    if isinstance(candidate, str) and candidate:
        return candidate
    if isinstance(candidate, int) and not isinstance(candidate, bool) and candidate > 0:
        return str(candidate)
    return None


def parent_charge(row: Record, ref: ResourceId, kind: ResourceKind) -> Charge | None:
    """Use exactly the matching parent amount and only its explicit currency."""
    source = row.get("source")
    if not isinstance(source, str) or not source:
        raise MalformedResponseError(DESCRIPTION, "missing charge source")
    if source != f"{kind.value}-{ref.native_id}":
        return None
    if "type" in row and row["type"] != kind.value:
        raise MalformedResponseError(DESCRIPTION, "contradictory charge kind")
    currency = row.get("currency")
    amount = exact(row.get("amount"))
    if (
        not isinstance(currency, str)
        or not _CURRENCY.fullmatch(currency)
        or amount is None
    ):
        raise MalformedResponseError(
            DESCRIPTION, "unverified charge amount or currency"
        )
    start, end = _timestamp(row, "start"), _timestamp(row, "end")
    if end < start:
        raise MalformedResponseError(DESCRIPTION, "reversed charge period")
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
