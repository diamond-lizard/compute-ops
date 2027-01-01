#!/usr/bin/env python3
# Phrase the cost, bandwidth and host-key lines of an instance destruction warning.
"""Accepted price is shown as recorded; observed charges come from vast.ai."""

from decimal import Decimal
from typing import TYPE_CHECKING, Final

from compute_ops.core.costs import describe_cost, elapsed_hours
from compute_ops.core.state.damaged_price import DAMAGED_PRICE
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.vast_payloads import Record, optional_number

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_charges import BandwidthCharges

HOST_KEY_NOTE = "destroying is irreversible; the host key record goes too"
NO_START_NOTE = (
    "; billed bandwidth is unavailable (vast.ai reports no usable start time)"
)
NONE_SHOWN_NOTE = (
    "; billed bandwidth: none shown yet by vast.ai; this does not mean zero"
)
_CAUSE_WORDS: Final = {
    FailureCause.AUTH: "authentication",
    FailureCause.OTHER: "request refused",
}


def detail(
    record: Record,
    price: Decimal | None,
    now: float,
    bandwidth: BandwidthCharges | FailureCause | None,
    *,
    damaged: bool = False,
) -> str:
    """Return the cost line for one instance, plus the host-key note.

    A ``FailureCause`` says why the billed charges could not be read, and None
    means they were not read because the record has no usable start time: both
    are reported rather than shown as nothing billed.
    """
    started = started_at(record)
    if price is None:
        known = DAMAGED_PRICE if damaged else "not recorded here"
        cost = f"its accepted price is {known}, so its accrued cost cannot be estimated"
    elif started is None:
        cost = (
            f"accepted at ${price:.3f}/hour; vast.ai reports no start "
            "time, so what has accrued cannot be estimated"
        )
    else:
        cost = describe_cost(
            price,
            elapsed_hours(started, now),
            inet_down_cost=optional_number(record, "inet_down_cost"),
            inet_up_cost=optional_number(record, "inet_up_cost"),
        )
    billed = NO_START_NOTE if bandwidth is None else _billed(bandwidth)
    return f"{cost}{billed}; {HOST_KEY_NOTE}"


def _dollars(amount: Decimal) -> str:
    """Return a listed total in dollars, never showing a non-zero one as zero."""
    cents = f"{amount:.2f}"
    if amount and not Decimal(cents):
        return "less than $0.01" if amount > 0 else "a credit under $0.01"
    return f"${cents}"


def _billed(bandwidth: BandwidthCharges | FailureCause) -> str:
    """Return the clause on billed bandwidth, or on why none can be shown."""
    if isinstance(bandwidth, FailureCause):
        cause = _CAUSE_WORDS.get(bandwidth, bandwidth.value.replace("_", " "))
        return (
            f"; bandwidth charges so far are unavailable ({cause}); "
            "this does not mean zero"
        )
    down, up = bandwidth.down_dollars, bandwidth.up_dollars
    if down is None:
        if up is None:
            return NONE_SHOWN_NOTE
        return (
            f"; vast.ai has billed {_dollars(up)} uploading so far; "
            "downloading: none shown yet"
        )
    if up is None:
        return (
            f"; vast.ai has billed {_dollars(down)} downloading so far; "
            "uploading: none shown yet"
        )
    return (
        f"; vast.ai has billed {_dollars(down)} downloading "
        f"and {_dollars(up)} uploading so far"
    )
