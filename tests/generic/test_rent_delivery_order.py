#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_delivery_order.py
"""A failed rental's report deletes the volume only after its instance."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from rent_prior_support import (
    AFTER,
    BILLING,
    DISK,
    DROP_DISK,
    DROP_MACHINE,
    LEFT,
    LEFT_DISK,
    MACHINE,
    origin,
    work,
)

from compute_ops.core.rent_delivery_stages import detail
from compute_ops.core.rental_resource_report import resources

if TYPE_CHECKING:
    from compute_ops.core.state.cleanup_state import Cleanup

KEPT = "volume vast:55 is kept and may still exist and be billing"
HELD = f"volume vast:55 is kept: instance vast:7421 is not known to be gone; {BILLING}"
UNSEEN = f"instance with label lbl was not identified; {BILLING}"
BY_LABEL = (
    ", only after the instance with label lbl is gone and its rental attempt is "
    "released with forget --rental-attempt"
)
MACHINE_SAID = f"why; {LEFT}{DROP_MACHINE}"


@pytest.mark.parametrize(
    ("rental", "expected"),
    [
        pytest.param(
            work(origin(MACHINE), origin(DISK)),
            f"{MACHINE_SAID}; {LEFT_DISK}{DROP_DISK}{AFTER}",
            id="both-survive",
        ),
        pytest.param(
            work(origin(MACHINE), origin(DISK), "retired"),
            f"{MACHINE_SAID}; {KEPT}{DROP_DISK}{AFTER}",
            id="kept-volume-with-command",
        ),
        pytest.param(
            work(origin(MACHINE, acked=True), origin(DISK)),
            f"{MACHINE_SAID}; {HELD}{DROP_DISK}{AFTER}",
            id="volume-held-for-instance",
        ),
        pytest.param(
            work(origin(None), origin(DISK)),
            f"why; {UNSEEN}; {LEFT_DISK}{DROP_DISK}{BY_LABEL}",
            id="unidentified-instance",
        ),
        pytest.param(
            work(origin(MACHINE, gone=True), origin(DISK)),
            f"why; {LEFT_DISK}{DROP_DISK}",
            id="instance-gone",
        ),
        pytest.param(
            replace(work(origin(MACHINE), origin(DISK)), instance=None),
            f"why; {LEFT_DISK}{DROP_DISK}",
            id="no-instance",
        ),
    ],
)
def test_the_report_names_the_instance_first(rental: Cleanup, expected: str) -> None:
    reports = resources(rental, "compute-ops")
    assert detail("why", reports, "compute-ops") == expected


def test_a_resource_line_with_the_command_says_the_order_too() -> None:
    reports = resources(work(origin(MACHINE), origin(DISK), "retired"), "compute-ops")
    assert reports[-1].detail == f"{KEPT}{DROP_DISK}{AFTER}"
