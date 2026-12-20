#!/usr/bin/env python3
# Phrase the cost, bandwidth and host-key lines of an instance destruction warning.
"""Accepted price is shown as recorded; observed charges come from vast.ai."""

from typing import TYPE_CHECKING

from compute_ops.core.costs import describe_cost, elapsed_hours
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.vast_payloads import Record, optional_number

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.providers.vast.vast_charges import BandwidthCharges

HOST_KEY_NOTE = "destroying is irreversible; the host key record goes too"


def detail(
    record: Record,
    price: Decimal | None,
    now: float,
    bandwidth: BandwidthCharges | None,
) -> str:
    """Return the cost line for one instance, plus the host-key note."""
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
    bill = (
        ""
        if bandwidth is None
        else (
            f"; vast.ai has billed ${bandwidth.down_dollars:.2f} downloading "
            f"and ${bandwidth.up_dollars:.2f} uploading so far"
        )
    )
    return f"{cost}{bill}; {HOST_KEY_NOTE}"
