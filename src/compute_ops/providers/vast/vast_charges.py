"""Reading what vast.ai's own ledger says one contract was billed for bandwidth.

Hourly rent can be estimated from a price and a clock, but bandwidth is
billed after the fact, from bytes actually moved at whatever rate the host
published. Where telling those apart matters most --- just before destroying
something --- this fetches vast.ai's own numbers instead of deriving any.

Absence and zero are kept apart: a direction with no entry in any matching row
is not listed, which shows nothing about what moved. Only listed amounts are
summed. A ledger that cannot be read whole, or holds a row or item that cannot
be attributed, gives no amounts at all: it is refused.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.charge_scan import charge_rows
from compute_ops.providers.vast.vast_charge_pages import DESCRIPTION
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient

LARGEST_EXPONENT = 12  # no contract is billed trillions of dollars


@dataclass(frozen=True)
class BandwidthCharges:
    """Dollars vast.ai lists for moving data; None where it lists no entry."""

    down_dollars: Decimal | None
    up_dollars: Decimal | None


def item_amounts(items: Sequence[object], kind: str) -> list[Decimal]:
    """Return the dollar amounts a row's items carry for one charge type."""
    amounts: list[Decimal] = []
    for item in items:
        if not isinstance(item, Mapping):
            raise MalformedResponseError(DESCRIPTION, "a charge item is not a record")
        named = item.get("type")
        if not isinstance(named, str):
            raise MalformedResponseError(DESCRIPTION, "a charge item names no type")
        if named != kind:
            continue
        amount = exact(item.get("amount"))
        if amount is None:
            raise MalformedResponseError(
                DESCRIPTION, f"a '{kind}' item carries no numeric amount"
            )
        if amount.adjusted() > LARGEST_EXPONENT:
            raise MalformedResponseError(
                DESCRIPTION, f"a '{kind}' amount is implausibly large"
            )
        amounts.append(amount)
    return amounts


def _total(amounts: Sequence[Decimal]) -> Decimal | None:
    """Return the sum of the listed amounts, or None where none is listed."""
    return sum(amounts, Decimal(0)) if amounts else None


def bandwidth_charges(
    client: VastClient,
    contract_id: int,
    since_unix: int,
    until_unix: int,
) -> BandwidthCharges:
    """Sum the listed bwd/bwu charges for one contract over a window.

    Every page is followed to the counted end --- instances bill one row per
    day, and stopping early would read as "billed nothing yet" when the answer
    sat on a later page. The endpoint is rate-limited to roughly one request each second
    (x-rate-limit threshold 1.0), whose refusals Recovery already retries like
    any other read, so nothing here adds pacing of its own.
    """
    down: list[Decimal] = []
    up: list[Decimal] = []
    source = f"instance-{contract_id}"
    for row in charge_rows(client, ResourceKind.INSTANCE, since_unix, until_unix):
        billed_to = row.get("source")
        if not isinstance(billed_to, str) or not billed_to:
            raise MalformedResponseError(DESCRIPTION, "missing charge source")
        if billed_to != source:
            continue
        items = row.get("items")
        if not isinstance(items, Sequence) or isinstance(items, str | bytes):
            raise MalformedResponseError(
                DESCRIPTION, "a matching charge row holds no item list"
            )
        down += item_amounts(items, "bwd")
        up += item_amounts(items, "bwu")
    return BandwidthCharges(_total(down), _total(up))
