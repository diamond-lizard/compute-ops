#!/usr/bin/env python3
# Phrase the cost, bandwidth and host-key lines of an instance destruction warning.
"""Accepted price is shown as recorded; observed charges come from vast.ai."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.costs import describe_cost, elapsed_hours
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.vast_payloads import Record, optional_number

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.providers.vast.vast_charges import BandwidthCharges

HOST_KEY_NOTE = "destroying is irreversible; the host key record goes too"
NO_START_NOTE = (
    "; billed bandwidth is unavailable (vast.ai reports no usable start time)"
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
) -> str:
    """Return the cost line for one instance, plus the host-key note.

    A ``FailureCause`` says why the billed charges could not be read, and a
    record with no usable start time gives nothing to read them from: both are
    reported rather than shown as nothing billed. Otherwise None is a contract
    never billed.
    """
    started = started_at(record)
    if price is None:
        cost = (
            "its accepted price is not recorded here, so its accrued "
            "cost cannot be estimated"
        )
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
    billed = NO_START_NOTE if started is None else _billed(bandwidth)
    return f"{cost}{billed}; {HOST_KEY_NOTE}"


def _billed(bandwidth: BandwidthCharges | FailureCause | None) -> str:
    """Return the clause on billed bandwidth, empty where there is none."""
    if bandwidth is None:
        return ""
    if isinstance(bandwidth, FailureCause):
        cause = _CAUSE_WORDS.get(bandwidth, bandwidth.value.replace("_", " "))
        return (
            f"; bandwidth charges so far are unavailable ({cause}); "
            "this does not mean zero"
        )
    return (
        f"; vast.ai has billed ${bandwidth.down_dollars:.2f} downloading "
        f"and ${bandwidth.up_dollars:.2f} uploading so far"
    )
