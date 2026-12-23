#!/usr/bin/env python3
# Read exact label evidence from an unfiltered Vast instance inventory.
"""Validate the entire traversal before drawing conclusions from instance labels."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_observation import Inconclusive, observe_label
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.vast_instance_listing import (
    DESCRIPTION,
    PAGE_LIMIT,
    page_call,
)
from compute_ops.providers.vast.vast_payloads import (
    field_under,
    records_under,
    whole_number_under,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def _next_token(page: object) -> str | None:
    value = field_under(page, "next_token", DESCRIPTION)
    if value is None or (isinstance(value, str) and value.strip()):
        return value
    raise MalformedResponseError(DESCRIPTION, "invalid inventory cursor")


def _distinct_ids(records: list[Record], seen: set[int]) -> None:
    for record in records:
        identifier = whole_number_under(record, "id", DESCRIPTION)
        if identifier <= 0 or identifier in seen:
            raise MalformedResponseError(
                DESCRIPTION, "invalid or duplicate instance identifier"
            )
        seen.add(identifier)


def complete_instance_records(client: VastClient) -> list[Record]:
    """Return rows only after a complete, internally consistent traversal."""
    found: list[Record] = []
    tokens: set[str] = set()
    ids: set[int] = set()
    token: str | None = None
    total: int | None = None
    while True:
        page = client.perform(page_call(None, PAGE_LIMIT, token))
        count = whole_number_under(page, "total_instances", DESCRIPTION)
        records = records_under(page, "instances", DESCRIPTION)
        token = _next_token(page)
        _distinct_ids(records, ids)
        if count < len(ids) or (total is not None and count != total):
            raise MalformedResponseError(DESCRIPTION, "inconsistent instance count")
        found.extend(records)
        if token is None:
            break
        if not records or token in tokens or count == len(ids):
            raise MalformedResponseError(
                DESCRIPTION, "inventory cursor does not advance"
            )
        tokens.add(token)
        total = count
    if count != len(ids):
        raise MalformedResponseError(DESCRIPTION, "incomplete instance count")
    return found


def _label(record: Record) -> str | None:
    value = record.get("label")
    return value if isinstance(value, str) and value else None


def _native(record: Record) -> str:
    """Name a row whose identifier the traversal already validated."""
    return str(record["id"])


def observe_instance_label(client: VastClient, label: str) -> LookupResult[Record]:
    """Distinguish a unique exact label from a negative, hidden or incomplete read.

    One exact match stands beside unlabelled instances; without one they are
    named. This is current inventory evidence, not proof of account ownership or
    that an outstanding create will never surface.
    """
    try:
        records = complete_instance_records(client)
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
    except VastApiError:
        return Inconclusive.FAILED_READ
    return observe_label(records, label, _label, complete=True, unlabelled_id=_native)
