#!/usr/bin/env python3
# Record instances, volumes and pins in a disposable root through public effects.
"""Each builder runs a real rental or adoption; nothing is inserted by SQL."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import FRESH, MOUNT
from pin_fixtures import bootstrap_pending, usable
from rental_fixtures import running
from resource_fixtures import adopted
from state_fixtures import committed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.state.resources import Resource


def _shown(place: Site, found: Resource) -> None:
    """Record that a provider read has returned this instance."""
    target = found.target
    bound = place.bound
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        record_sighting(db, target.identity, target.kind, 7)


def instance(place: Site, native: str = "9", *, unseen: bool = False) -> Resource:
    """Record a confirmed rental instance with nothing pinned yet.

    A provider read has returned it unless it is to be ``unseen``.
    """
    with running(place.bound) as run:
        found = run.confirm(native)
    if not unseen:
        _shown(place, found)
    return found


def pinned_instance(place: Site, native: str = "9") -> Resource:
    """Record a confirmed rental instance whose pin file holds a key."""
    with running(place.bound) as run:
        found = run.confirm(native)
        usable(run, bootstrap_pending(run, found), "SHA256:first")
    return found


def fresh_rental(place: Site, *, unseen: bool = False) -> tuple[Resource, Resource]:
    """Record a rental's own new volume ("11") and its instance ("9")."""
    with running(place.bound, FRESH) as run:
        disk = run.confirm("11")
        run.dispatch_instance()
        machine = run.confirm("9")
    if not unseen:
        _shown(place, machine)
    return disk, machine


def reused_rental(place: Site, *, unseen: bool = False) -> tuple[Resource, Resource]:
    """Record a manual volume ("11") and a rental instance ("9") mounting it."""
    disk = adopted(place.bound, "11", ResourceKind.VOLUME)
    mount = replace(MOUNT, existing=disk.target.identity)
    with running(place.bound, replace(FRESH, attachment=mount)) as run:
        machine = run.confirm("9")
    if not unseen:
        _shown(place, machine)
    return disk, machine
