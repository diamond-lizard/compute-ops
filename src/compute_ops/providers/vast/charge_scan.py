#!/usr/bin/env python3
# Read one fixed Vast charge window to the explicit, counted end.
"""Reject nonadvancing cursors and inconsistent billing page totals."""

import json
from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_charge_pages import (
    CHARGES_PATH,
    DESCRIPTION,
    PAGE_LIMIT,
)
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import (
    field_under,
    records_under,
    whole_number_under,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def _next_cursor(page: object) -> str | None:
    value = field_under(page, "next_token", DESCRIPTION)
    if value is None or (isinstance(value, str) and value.strip()):
        return value
    raise MalformedResponseError(DESCRIPTION, "invalid charge cursor")


def charge_rows(
    client: VastClient, kind: ResourceKind, since: int, until: int
) -> Iterator[Record]:
    """Yield individually validated pages; preserve their prefix if a read fails."""
    filters = {"day": {"gte": since, "lte": until}, "type": {"in": [kind.value]}}
    base = {
        "select_filters": json.dumps(filters),
        "format": "table",
        "limit": str(PAGE_LIMIT),
    }
    query = base
    seen: set[str] = set()
    count = 0
    expected: int | None = None
    while True:
        page = client.perform(
            ApiCall(CallKind.READ, "GET", CHARGES_PATH, DESCRIPTION, query=query)
        )
        rows = records_under(page, "results", DESCRIPTION)
        total = whole_number_under(page, "total", DESCRIPTION)
        next_cursor = _next_cursor(page)
        count += len(rows)
        if count > total or (expected is not None and total != expected):
            raise MalformedResponseError(DESCRIPTION, "inconsistent charge total")
        if next_cursor is None and count != total:
            raise MalformedResponseError(DESCRIPTION, "incomplete charge total")
        if next_cursor is not None and (
            not rows or next_cursor in seen or count == total
        ):
            raise MalformedResponseError(DESCRIPTION, "charge cursor does not advance")
        yield from rows
        if next_cursor is None:
            return
        seen.add(next_cursor)
        expected = total
        query = {**base, "after_token": next_cursor}
