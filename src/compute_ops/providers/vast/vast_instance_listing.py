"""Reading back every instance the account actually has.

The listing is paginated in pages of at most twenty-five, so stopping at the
first page would quietly under-report what exists --- exactly the mistake a
check against vast.ai's own state must never make. Every page is therefore
followed to the end.
"""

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
    from collections.abc import Mapping

    from compute_ops.providers.vast.vast_client import VastClient

INSTANCE_LISTING_PATH = "/api/v1/instances/"
PAGE_LIMIT = 25
DESCRIPTION = "list your instances"


def list_instances(
    client: VastClient,
    filters: Mapping[str, object] | None = None,
    page_size: int = PAGE_LIMIT,
) -> list[Record]:
    """Return every instance matching the filters, across all pages.

    Filtering by label is what makes it possible to ask vast.ai what a creation
    attempt whose outcome was never learned actually did.
    """
    found: list[Record] = []
    token: str | None = None
    more = True
    while more:
        page = client.perform(page_call(filters, page_size, token))
        found.extend(records_under(page, "instances", DESCRIPTION))
        token = optional_text_under(page, "next_token")
        more = token is not None
    return found


def page_call(
    filters: Mapping[str, object] | None,
    page_size: int,
    token: str | None,
) -> ApiCall:
    """Return the call fetching one page of the instance listing."""
    query = {"limit": str(page_size)}
    if filters:
        query["select_filters"] = json.dumps(dict(filters))
    if token is not None:
        query["after_token"] = token
    return ApiCall(
        CallKind.READ,
        "GET",
        INSTANCE_LISTING_PATH,
        DESCRIPTION,
        query=query,
    )
