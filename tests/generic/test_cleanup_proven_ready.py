#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_proven_ready.py
"""A rental proven ready is never reported failed or advised to be destroyed."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fake_openssh import FakeOpenSsh
from local_failure_support import delivered
from readiness_fakes import World
from rent_delivery_support import Site, plan_of
from rental_selection_market_support import selection_ports
from rental_selection_terms_support import ASK
from test_rent_delivery import deleter
from unsaved_create_support import Clock

from compute_ops.api_outcomes import RentResult, RentStatus
from compute_ops.cli.rent_outcome import outcome
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


class Later(Clock):
    """A clock which gives ``skip`` readings before its queued failures."""

    skip = 0

    def __call__(self) -> int:
        """Count down the good readings, then behave as the plain clock."""
        if self.skip:
            self.skip -= 1
            return self.ticks()
        return Clock.__call__(self)


class Filling(FakeOpenSsh):
    """Once the key is read, save the pin and then fail ``failures`` writes."""

    def __init__(self, clock: Later, failures: int) -> None:
        """Arm the clock from inside ssh-keygen."""
        super().__init__()
        self.clock, self.count, self.read = clock, failures, False

    def keygen(self, path: Path) -> CommandResult:
        """Let the pin write pass and fail what follows it."""
        self.read, self.clock.skip = True, 1
        self.clock.failures.extend(OSError("disk full") for _ in range(self.count))
        return super().keygen(path)


@pytest.mark.parametrize("unverifiable", [False, True])
def test_a_failure_after_readiness_still_reports_ready(
    tmp_path: Path, *, unverifiable: bool
) -> None:
    clock = Later()
    ssh = Filling(clock, 1 if unverifiable else 2)
    port = deleter()
    site = Site(parent=tmp_path, port=port, world=World(fake=ssh))
    site.access = replace(site.access, clock=clock)

    def checked() -> VerifiedAccount | ProviderFailure:
        if unverifiable and ssh.read:
            message = "route lost"
            raise OSError(message)
        return site.market.check_access()

    selection = replace(selection_ports(site.market, site), check_access=checked)
    done = delivered(site, plan_of(site, ASK), selection=selection)
    assert (done.status, port.sends) == (Status.READY, [])
    assert done.readiness is not None
    assert done.instance is not None
    assert "readiness was already complete" in done.detail
    assert "disk full" in done.detail
    assert "destroy" not in done.detail
    for shown in (done, replace(done, readiness=None)):
        said = outcome(RentResult(RentStatus.RENTED, "ready", shown), [])
        assert said.startswith("Rented instance vast:4242: ")
