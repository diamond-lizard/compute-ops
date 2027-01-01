#!/usr/bin/env python3
# Keep a vanished record while other writers work, with make pytest.
"""Only an explicit action on a record removes it, whatever a writer is shown."""

from typing import TYPE_CHECKING

from destroy_answers import DELETED, EMPTY, LIVE
from destroy_ledger import recorded
from destroy_records import instance
from destroy_support import destroy_instance, site
from fake_transport import ScriptedTransport
from readiness_fakes import INSTANCE
from rent_delivery_support import Site, plan_of, ports_of
from rental_selection_market_support import selection_ports
from rental_selection_terms_support import ASK
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

# Neither is in any listing below.
VANISHED = (("instance", "77"), ("volume", "88"))
VANISHED_KEYS = tuple((ResourceKind(kind), native) for kind, native in VANISHED)


def vanished(bound: Bound) -> None:
    """Record one instance and one volume which the provider no longer has."""
    adopted(bound, "77", ResourceKind.INSTANCE)
    adopted(bound, "88", ResourceKind.VOLUME)


def test_destroying_another_instance_keeps_vanished_records(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place)
    vanished(place.bound)
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance(place, transport)
    assert len(transport.requests) == 3
    assert recorded(place) == VANISHED


def test_a_new_rental_keeps_vanished_records(tmp_path: Path) -> None:
    place = Site(parent=tmp_path, port=None)
    vanished(place.bound)
    plan = plan_of(place, ASK)
    with writer(place.access.root) as owner:
        ports = selection_ports(place.market, place), ports_of(place)
        done = deliver(owner, place.access, plan, *ports, None)
    assert done.status is Status.READY
    with viewed(place.bound.root) as db:
        kept = {(r.target.kind, r.target.identity.native_id) for r in recorded_all(db)}
    assert kept == {(ResourceKind.INSTANCE, INSTANCE.native_id), *VANISHED_KEYS}
