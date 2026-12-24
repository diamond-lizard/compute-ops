#!/usr/bin/env python3
# Build installations holding each kind of row that proves a provider read.
"""Every row is written by the production path that writes it, never by SQL."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator, named, run
from adoption_support import FakePort
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_records import instance
from destroy_recovery_support import restore
from destroy_support import destroy_instance, site
from fake_transport import ScriptedTransport
from rental_fixtures import running
from sighting_pin_support import bootstrapped, host_key_only, pending_pin_only

from compute_ops.core.state.resources import Provenance
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

type Build = Callable[[Path], Site]


def _recovered(parent: Path) -> Site:
    """Identify an instance by its label."""
    place = site(parent)
    with running(place.bound) as execution:
        execution.confirm("9", Provenance.RECOVERED)
    return place


def _destroyed(parent: Path) -> Site:
    """Delete an instance after a live read."""
    place = site(parent)
    instance(place, unseen=True)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    return place


def retained(parent: Path) -> Site:
    """Retain a restored instance from a live match."""
    place = site(parent)
    found = instance(place, unseen=True)
    restore(place)
    port = FakePort({(ResourceKind.INSTANCE, "9"): found.target.label})
    request = named(ResourceKind.INSTANCE, "9")
    run(place, port, request, Operator().confirmation())
    return place


EVIDENCE: tuple[Build, ...] = (
    _recovered,
    bootstrapped,
    pending_pin_only,
    host_key_only,
    _destroyed,
    retained,
)
