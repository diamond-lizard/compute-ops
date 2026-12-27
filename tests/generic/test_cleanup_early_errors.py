#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_early_errors.py
"""Without a proven ID, or without any create, nothing may be deleted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from local_failure_support import delivered
from readiness_fakes import INSTANCE
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import deleter
from unsaved_create_support import Clock

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId


def test_an_unsaved_id_is_named_and_nothing_is_deleted(tmp_path: Path) -> None:
    site, clock = Site(parent=tmp_path, port=deleter()), Clock()
    site.access = replace(site.access, clock=clock)

    def arm() -> ResourceId:
        clock.failures.append(OSError("disk full"))
        return INSTANCE

    site.instances = [arm]
    done = delivered(site, plan_of(site))
    assert site.port is not None
    assert (done.status, site.port.calls) == (Status.FAILED, [])
    assert "vast:4242" in done.detail
    assert site.instance_orders[0].attempt.label in done.detail
    assert "did not complete; it may exist and be billing: disk full" in done.detail


class Stale(float):
    """A wait bound whose second check finds the state stale, before any send."""

    checks = 0

    def __gt__(self, other: float) -> bool:
        """Pass the check made on entry and fail the one before the create."""
        self.checks += 1
        if self.checks > 1:
            message = "stale before any create"
            raise StateError(message)
        return float(self) > other


def test_an_error_before_any_create_is_raised_and_nothing_is_deleted(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=deleter())
    ports = ports_of(site)
    ports = replace(ports, waiting=replace(ports.waiting, timeout_seconds=Stale(60)))
    with pytest.raises(StateError, match="stale before any create"):
        delivered(site, plan_of(site), ports)
    assert site.port is not None
    assert (site.volume_orders, site.instance_orders, site.port.calls) == ([], [], [])
