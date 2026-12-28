#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_blacklist_note_write.py
"""A stop while the guarded write is being opened stores nothing and frees it."""

import os
from typing import TYPE_CHECKING

import pytest
from auto_blacklist_support import entries
from auto_blacklist_text import ADD, FAILED_REASON
from blacklist_support import revision
from fake_access import access_in
from rental_selection_support import offer

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.failed_startup import FailedStartup
from compute_ops.core.last_report import LastReport
from compute_ops.core.rent_blacklist import noted
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

STARTUP = FailedStartup(ResourceId("vast", "4242"), FAILED_REASON, LastReport())


@pytest.mark.parametrize("stop", [OSError("disk full"), KeyboardInterrupt()])
def test_a_stop_inside_the_write_stores_nothing(
    tmp_path: Path, stop: BaseException
) -> None:
    access, bound, _ = access_in(tmp_path)
    before = revision(bound)
    reached: list[int] = []

    def sync(directory: int) -> None:
        # only the write opens the installation with the writer
        if not reached:
            reached.append(directory)
            raise stop
        os.fsync(directory)

    done = Delivery(Status.FAILED, "why", startup=STARTUP)
    with writer(access.root, sync_directory=sync) as owner:
        stopped = noted(owner, access, offer(), done)
        assert (entries(access.root), revision(bound)) == ((), before)
        again = noted(owner, access, offer(), done)
    said = (
        "It is not known whether vast machine 20 was added to the blacklist: "
        "interrupted by the operator."
        if isinstance(stop, KeyboardInterrupt)
        else "vast machine 20 could not be confirmed as added to the blacklist: "
        f"Cannot sync publication at {bound.root.resolve()}; inspect before writing."
    )
    assert len(reached) == 1
    assert (stopped.detail, stopped.blacklisting) == ("why", Blacklisting.FAILED)
    assert stopped.blacklist_note == f"{said} To add it, {ADD}"
    assert again.blacklisting is Blacklisting.ADDED
    assert len(entries(access.root)) == 1
