#!/usr/bin/env python3
# Record instances, volumes and pins in a disposable root through public effects.
"""Each builder runs a real rental or adoption; nothing is inserted by SQL."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, MOUNT
from pin_fixtures import bootstrap_pending, usable
from rental_fixtures import running
from resource_fixtures import adopted

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.state.resources import Resource


def instance(place: Site, native: str = "9") -> Resource:
    """Record a confirmed rental instance; nothing is pinned yet."""
    with running(place.bound) as run:
        return run.confirm(native)


def pinned_instance(place: Site, native: str = "9") -> Resource:
    """Record a confirmed rental instance whose pin file holds a key."""
    with running(place.bound) as run:
        found = run.confirm(native)
        usable(run, bootstrap_pending(run, found), "SHA256:first")
    return found


def fresh_rental(place: Site) -> tuple[Resource, Resource]:
    """Record a rental's own new volume ("11") and its instance ("9")."""
    with running(place.bound, FRESH) as run:
        disk = run.confirm("11")
        run.dispatch_instance()
        machine = run.confirm("9")
    return disk, machine


def reused_rental(place: Site) -> tuple[Resource, Resource]:
    """Record a manual volume ("11") and a rental instance ("9") mounting it."""
    disk = adopted(place.bound, "11", ResourceKind.VOLUME)
    mount = replace(MOUNT, existing=disk.target.identity)
    with running(place.bound, replace(FRESH, attachment=mount)) as run:
        machine = run.confirm("9")
    return disk, machine
