"""Reading what vast.ai's own ledger says one contract was billed for bandwidth.

Hourly rent can be estimated from a price and a clock, but bandwidth is
billed after the fact, from bytes actually moved at whatever rate the host
published. Where telling those apart matters most --- just before destroying
something --- this fetches vast.ai's own numbers instead of deriving any.

Absence and zero are distinguished here: a contract never billed has no rows
yet, while a row without bandwidth entries really did move nothing chargeable.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from vast_engine.api_call import ApiCall
from vast_engine.call_kinds import CallKind
from vast_engine.vast_client import VastClient
from vast_engine.vast_errors import MalformedResponseError
from vast_engine.vast_payloads import optional_text_under, records_under

CHARGES_PATH = "/api/v0/charges/"
PAGE_LIMIT = 500  # the largest page this endpoint grants
DESCRIPTION = "read your billing charges"


@dataclass(frozen=True)
class BandwidthCharges:
    """What vast.ai reports billing one contract for moving data, in dollars."""

    down_dollars: float
    up_dollars: float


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


def item_amounts(items: Sequence[object], kind: str) -> list[float]:
    """Return the dollar amounts a row's items carry for one charge type."""
    amounts: list[float] = []
    for item in items:
        if not isinstance(item, Mapping) or item.get("type") != kind:
            continue
        amount = item.get("amount")
        if isinstance(amount, bool) or not isinstance(amount, int | float):
            raise MalformedResponseError(
                DESCRIPTION, f"a '{kind}' item carries no numeric amount"
            )
        amounts.append(float(amount))
    return amounts


def bandwidth_charges(
    client: VastClient,
    contract_id: int,
    since_unix: int,
    until_unix: int,
) -> BandwidthCharges | None:
    """Sum bwd/bwu charges for one contract over a window, or None if never billed.

    Every page is followed to the end --- instances bill one row per day, and
    stopping early would read as "billed nothing yet" when the answer sat on a
    later page. The endpoint is rate-limited to roughly one request each second
    (x-rate-limit threshold 1.0), whose refusals Recovery already retries like
    any other read, so nothing here adds pacing of its own.
    """
    down = 0.0
    up = 0.0
    matched = False
    token: str | None = None
    more = True
    source = f"instance-{contract_id}"
    while more:
        page = client.perform(page_call(since_unix, until_unix, token))
        token = optional_text_under(page, "next_token")
        more = token is not None
        rows = records_under(page, "results", DESCRIPTION)
        for row in rows:
            if row.get("source") != source:
                continue
            matched = True
            items = row.get("items")
            if not isinstance(items, Sequence) or isinstance(items, str | bytes):
                raise MalformedResponseError(
                    DESCRIPTION, "a matching charge row holds no item list"
                )
            down += sum(item_amounts(items, "bwd"))
            up += sum(item_amounts(items, "bwu"))
    return BandwidthCharges(down, up) if matched else None
