#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_prior_resources.py
"""What earlier rentals left is named with its command, and nothing else is."""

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
    said,
    work,
)

from compute_ops.core.rental_recovery_report import Handled, Recovery
from compute_ops.core.rental_resource_report import resources

if TYPE_CHECKING:
    from compute_ops.core.state.cleanup_state import Cleanup

KEPT = "volume vast:55 is kept and may still exist and be billing"
HELD = f"volume vast:55 is kept: instance vast:7421 is not known to be gone; {BILLING}"
UNSEEN = f"instance with label lbl was not identified; {BILLING}"
RETAINED = (
    "volume vast:55 existed before this rental and is retained; it is not deleted"
)
MACHINE_LINE = f"  {LEFT}{DROP_MACHINE}"


@pytest.mark.parametrize(
    ("rental", "expected"),
    [
        pytest.param(
            work(origin(MACHINE), origin(DISK)),
            [MACHINE_LINE, f"  {LEFT_DISK}{DROP_DISK}{AFTER}"],
            id="both-survive",
        ),
        pytest.param(
            work(origin(MACHINE), origin(DISK), "retired"),
            [MACHINE_LINE, f"  {KEPT}{DROP_DISK}{AFTER}"],
            id="kept-volume-with-command",
        ),
        pytest.param(
            work(origin(MACHINE, acked=True), origin(DISK)),
            [MACHINE_LINE, f"  {HELD}"],
            id="volume-held-for-instance",
        ),
        pytest.param(
            work(origin(None), origin(DISK)),
            [
                f"  {UNSEEN}",
                (
                    f"  {LEFT_DISK}{DROP_DISK}, only after the instance with label "
                    "lbl is gone and its rental attempt is released with forget "
                    "--rental-attempt"
                ),
            ],
            id="unidentified-instance",
        ),
        pytest.param(
            work(origin(MACHINE, gone=True), origin(DISK)),
            [f"  {LEFT_DISK}{DROP_DISK}"],
            id="instance-gone",
        ),
        pytest.param(
            work(origin(MACHINE, gone=True), None, existing=DISK),
            [f"  {RETAINED}"],
            id="retained-volume",
        ),
    ],
)
def test_only_an_identified_survivor_gets_a_command(
    rental: Cleanup, expected: list[str]
) -> None:
    reports = resources(rental, "compute-ops")
    item = Handled("op-1", resources=reports)
    assert said(Recovery((item,))) == ["Earlier rental op-1:", *expected]
