#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_report_lost.py
"""A cleanup which fails too still names what may be billing and what was sent."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING

from local_failure_ports import Arming
from local_failure_support import FULL, Raising, delivered
from readiness_fakes import World
from rent_delivery_support import Site, plan_of, ports_of
from rental_selection_market_support import selection_ports
from test_rent_delivery import deleter
from unsaved_create_support import Clock

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


def broken_site(folder: Path) -> tuple[Site, Clock]:
    """Return a site whose ssh launch fails, on a clock which can fail later."""
    ssh = Raising(OSError("no ssh"), at="ssh")
    site, clock = Site(parent=folder, port=deleter(), world=World(fake=ssh)), Clock()
    site.access = replace(site.access, clock=clock)
    return site, clock


def test_a_failed_account_check_names_the_instance_and_its_command(
    tmp_path: Path,
) -> None:
    site, _ = broken_site(tmp_path)

    def checked() -> VerifiedAccount | ProviderFailure:
        if site.world.fake.commands:
            message = "route lost"
            raise OSError(message)
        return site.market.check_access()

    selection = replace(selection_ports(site.market, site), check_access=checked)
    done = delivered(site, plan_of(site), selection=selection)
    label = site.instance_orders[0].attempt.label
    assert site.port is not None
    assert (done.status, site.port.sends) == (Status.FAILED, [])
    assert "no ssh; cleanup failed too: route lost." in done.detail
    named = f"Instance vast:4242 (label {label}) was not destroyed"
    assert f"{named}; it may still exist and be billing" in done.detail
    assert "`compute-ops destroy-instance vast:4242`" in done.detail
    assert "`compute-ops destroy-volume vast:0011`" in done.detail
    assert "solved, only after instance vast:4242 is gone." in done.detail
    records = (
        "record still kept of it with `compute-ops forget --instance vast:4242` or "
        "`compute-ops forget --volume vast:0011`."
    )
    assert done.detail.count(records) == 1
    assert done.detail.count("compute-ops forget") == 2


def test_a_full_disk_before_the_delete_says_it_was_not_destroyed(
    tmp_path: Path,
) -> None:
    site, clock = broken_site(tmp_path)
    port = deleter()

    def session(proof: VerifiedAccount) -> Resolved:
        clock.failures.append(sqlite3.OperationalError(FULL))
        return Resolved(port, proof)

    done = delivered(site, plan_of(site), replace(ports_of(site), session=session))
    assert (done.status, port.sends, clock.failures) == (Status.FAILED, [], [])
    assert f"too: State database operation failed: {FULL}." in done.detail
    assert "was not destroyed" in done.detail
    assert "could not be confirmed" not in done.detail


def test_a_full_disk_after_the_delete_never_claims_it_was_not_destroyed(
    tmp_path: Path,
) -> None:
    site, clock = broken_site(tmp_path)
    port = Arming(clock)
    site.port = port
    done = delivered(site, plan_of(site))
    assert port.sends == [("instance", "4242")]
    assert "Deletion of instance vast:4242" in done.detail
    assert "could not be confirmed here: check the Vast console first" in done.detail
    assert "Instance vast:4242 (label" not in done.detail
    assert "Volume vast:0011" in done.detail
