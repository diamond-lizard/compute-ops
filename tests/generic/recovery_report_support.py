#!/usr/bin/env python3
# Build restored, retained, manual and carried-pin installations for report tests.
"""Real state through public effects; only the provider listings are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_recovery_support import restored_unresolved
from adoption_support import FakePort
from attempt_support import FRESH
from checked_support import ACCOUNT, kept_pin
from common_report_support import seen, volume
from common_ssh_report_support import ENDPOINT
from destroy_recovery_support import restore
from destroy_support import site
from host_key_state import recovering
from rental_fixtures import running
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_fixtures import bind

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from retrieval_support import Pinned
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.provider_inventory import (
        InstanceInfo,
        SshEndpoint,
        VolumeInfo,
    )
    from compute_ops.providers.base.verified_account import VerifiedAccount

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME


def listing(
    account: VerifiedAccount,
    rows: tuple[InstanceInfo, ...] = (),
    disks: tuple[VolumeInfo, ...] | None = None,
) -> Script:
    """Script the one provider as ``account``: its instances and maybe volumes."""
    volumes = None if disks is None else batch(*disks)
    return Script("vast", account, batch(*rows), volumes)


def live(label: str, endpoint: SshEndpoint | None = ENDPOINT) -> InstanceInfo:
    """Show instance 9 under its recorded label at ``endpoint`` (None: unreported)."""
    return replace(seen("9", label), endpoint=endpoint)


def disk(label: str) -> VolumeInfo:
    """Show volume 11 under its recorded label."""
    return volume("11", label)


def carried_pin(parent: Path) -> Pinned:
    """Pin instance 9, then restore: the pin is carried and recovery is active."""
    held = kept_pin(parent, carried=False)
    recovering(held.bound.root, ACCOUNT)
    return held


def fresh_unclear_instance(parent: Path) -> tuple[Site, Resource, Attempt]:
    """Confirm a rental's own volume, leave its instance creation unclear, restore.

    Admission forbids a second rental while anything is unresolved, so one real
    rental is the only way to hold a confirmed record beside an open attempt.
    """
    place = site(parent)
    with running(place.bound, FRESH) as execution:
        stored = execution.confirm("11")
        sent = execution.dispatch_instance()
        execution.unclear()
    restore(place)
    return place, stored, sent


def retained_volume(parent: Path) -> tuple[Site, Attempt]:
    """Restore an unclear volume creation, then retain its exact live match."""
    place, attempt = restored_unresolved(parent, VOLUME)
    port = FakePort({(VOLUME, "11"): attempt.label})
    run(place, port, named(VOLUME, "11"), Operator().confirmation())
    return place, attempt


def manual_instance(parent: Path) -> tuple[Bound, Resource]:
    """Adopt instance 9 by hand in an ordinary installation."""
    bound = bind(parent)
    return bound, adopted(bound, "9", INSTANCE)
