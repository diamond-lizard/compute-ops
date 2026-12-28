#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_blacklist_note.py
"""Whatever stops the listing, the finished delivery comes back with its note."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from auto_blacklist_support import entries
from auto_blacklist_text import ADD, FAILED_REASON
from fake_access import access_in
from rental_selection_support import offer

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.failed_startup import FailedStartup
from compute_ops.core.last_report import LastReport
from compute_ops.core.rent_blacklist import noted
from compute_ops.core.rent_delivery_lost import unreleased
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state_access import StateAccess

UNADDED = "vast machine 20 could not be confirmed as added to the blacklist: "
UNKNOWN = (
    "It is not known whether vast machine 20 was added to the blacklist: "
    "interrupted by the operator."
)
STARTUP = FailedStartup(
    ResourceId("vast", "4242"), FAILED_REASON, LastReport("exited", "boom")
)


def _delivery(status: Status = Status.FAILED) -> Delivery:
    return Delivery(status, "why", startup=STARTUP)


def _noted(access: StateAccess, done: Delivery) -> Delivery:
    with writer(access.root) as owner:
        return noted(owner, access, offer(), done)


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (
            RuntimeError("SECRET"),
            UNADDED + "unexpected error in the program (RuntimeError).",
        ),
        (OSError("disk full"), UNADDED + "disk full."),
        (KeyboardInterrupt(), UNKNOWN),
    ],
    ids=["unexpected", "system", "interrupt"],
)
def test_the_delivery_survives_a_failing_clock_before_the_write(
    tmp_path: Path, error: BaseException, said: str
) -> None:
    access, _, _ = access_in(tmp_path)

    def clock() -> int:
        raise error

    done = _noted(replace(access, clock=clock), _delivery())
    assert (done.status, done.detail) == (Status.FAILED, "why")
    assert done.blacklisting is Blacklisting.FAILED
    assert done.blacklist_note == f"{said} To add it, {ADD}"
    assert entries(access.root) == ()
    kept = unreleased(done, OSError("stuck"), "compute-ops")
    assert (kept.blacklisting, kept.blacklist_note) == (
        done.blacklisting,
        done.blacklist_note,
    )


def test_the_entry_takes_its_time_from_the_clock(tmp_path: Path) -> None:
    access, _, _ = access_in(tmp_path)
    done = _noted(replace(access, clock=lambda: 77), _delivery())
    assert done.blacklisting is Blacklisting.ADDED
    [entry] = entries(access.root)
    assert entry.added_at == 77
    assert entry.report is not None
    assert entry.report.provider_message == "status exited: boom"


def test_a_rental_found_ready_lists_nothing(tmp_path: Path) -> None:
    access, _, _ = access_in(tmp_path)
    ready = _delivery(Status.READY)
    assert _noted(access, ready) is ready
    assert entries(access.root) == ()
