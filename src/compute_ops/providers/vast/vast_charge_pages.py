#!/usr/bin/env python3
# Page through vast.ai's charges ledger for one contract window.
"""Fetching every page of the charges ledger in a window, following each token."""

import json
from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_payloads import (
    Record,
    optional_text_under,
    records_under,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.vast.vast_client import VastClient

CHARGES_PATH = "/api/v0/charges/"
PAGE_LIMIT = 500  # the largest page this endpoint grants
DESCRIPTION = "read your billing charges"


def page_call(since_unix: int, until_unix: int, token: str | None) -> ApiCall:
    """Return the call fetching one page of the charges ledger."""
    filters = {
        "day": {"gte": since_unix, "lte": until_unix},
        "type": {"in": ["instance"]},
    }
    query = {"select_filters": json.dumps(filters), "limit": str(PAGE_LIMIT)}
    if token is not None:
        query["after_token"] = token
    return ApiCall(CallKind.READ, "GET", CHARGES_PATH, DESCRIPTION, query=query)


def ledger_rows(
    client: VastClient, since_unix: int, until_unix: int
) -> Iterator[Record]:
    """Yield the rows of every ledger page in the window, following each token."""
    token: str | None = None
    while True:
        page = client.perform(page_call(since_unix, until_unix, token))
        token = optional_text_under(page, "next_token")
        yield from records_under(page, "results", DESCRIPTION)
        if token is None:
            return
