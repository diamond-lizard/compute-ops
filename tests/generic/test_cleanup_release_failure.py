#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_release_failure.py
"""A lock which cannot be released must not replace the rental's result."""

from contextlib import ExitStack
from dataclasses import replace
from typing import TYPE_CHECKING

from bootstrap_support import located
from destroy_resume_support import KindPort
from local_failure_support import Raising
from readiness_fakes import World
from rent_delivery_support import FRESH, Site, plan_of, ports_of
from rental_selection_market_support import selection_ports
from rental_selection_terms_support import ASK
from test_rent_delivery import deleter

from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.ssh_target import SshTarget


def _stuck() -> None:
    message = "lock stuck"
    raise OSError(message)


def released_badly(site: Site, request: RentalSelection = FRESH) -> Delivery:
    """Deliver with an operation lock whose release raises."""
    plan, picked = plan_of(site, request), selection_ports(site.market, site)
    with writer(site.access.root) as owner:

        def held(found: Resource, seen: Callable[[], None], ask: object) -> SshTarget:
            stack, current = ExitStack(), owner.activity.current
            assert current is not None
            stack.callback(_stuck)
            owner.activity.retain(current, stack)
            return located(found, seen, ask)

        ports = replace(ports_of(site), target=held)
        return deliver(owner, site.access, plan, picked, ports, None)


def test_a_ready_rental_is_still_reported_ready(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    done = released_badly(site)
    assert done.status is Status.READY
    assert "releasing the rental's lock failed: lock stuck" in done.detail
    assert "vast:4242" in done.detail


def failing(folder: Path, port: KindPort) -> Site:
    """Return a site whose ssh cannot be launched, so that cleanup runs."""
    ssh = Raising(OSError("no ssh"), at="ssh")
    return Site(parent=folder, port=port, world=World(fake=ssh))


def lost_after_instance(folder: Path, request: RentalSelection) -> tuple[Site, str]:
    # Unconfirmed, the instance's delete ends the operation: its lock is released then.
    site = failing(folder, port := deleter())
    done = released_badly(site, request)
    assert (done.status, port.sends) == (Status.FAILED, [("instance", "4242")])
    assert "no ssh; cleanup failed too: lock stuck." in done.detail
    assert "Deletion of instance vast:4242" in done.detail
    assert "could not be confirmed here: check the Vast console first" in done.detail
    return site, done.detail


def test_without_a_volume_only_the_console_is_named(tmp_path: Path) -> None:
    assert "was not destroyed" not in lost_after_instance(tmp_path, ASK)[1]


def test_a_volume_between_the_deletes_is_left_named(tmp_path: Path) -> None:
    site, said = lost_after_instance(tmp_path, FRESH)
    left = f"Volume vast:0011 (label {site.volume_orders[0].attempt.label}) was not"
    assert f"{left} destroyed; it may still exist and be billing." in said
    assert "destroy-volume vast:0011`" in said


def test_a_release_failing_while_cleanup_is_unfinished_keeps_both_reasons(
    tmp_path: Path,
) -> None:
    port = KindPort([Presence.UNKNOWN])
    site = failing(tmp_path, port)
    done = released_badly(site)
    assert (done.status, port.sends) == (Status.FAILED, [])
    assert "no ssh" in done.detail
    assert "releasing the rental's lock failed: lock stuck" in done.detail
    assert f"(label {site.instance_orders[0].attempt.label})" in done.detail
