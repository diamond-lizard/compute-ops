#!/usr/bin/env python3
# Script a market, volumes, sends and deletions to drive one paid delivery in tests.
"""Real disposable state and writer; every provider call is a recorded fake."""

from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from bootstrap_support import HOST, PORT, located
from create_attempt_support import Lookup
from fake_access import access_in
from fake_waiting import FakeClock, instant_waiting
from readiness_fakes import INSTANCE, VOLUME, World, ports_for
from rental_selection_market_support import Market, selection_ports
from rental_selection_support import POLICY, volume
from rental_selection_terms_support import ASK, FakeVolumes

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent_delivery_types import DeliveryPorts
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.state.rental import Attachment, MountLevel
from compute_ops.providers.base.provider_observation import CompleteNegative, ExactMatch
from compute_ops.providers.base.ssh_target import SshTarget

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_resume_support import KindPort
    from state_fixtures import Bound

    from compute_ops.core import rent_delivery_types as made
    from compute_ops.core import rent_orders
    from compute_ops.core.rental_selection_types import PreparedRental, RentalSelection
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult

type Answer = ResourceId | BaseException | Callable[[], ResourceId]
MOUNT = Attachment("/data dir", MountLevel.EXACT, 120)
FRESH = replace(ASK, policy=replace(POLICY, attachment=MOUNT), new_volume_gb=128)
reach = partial(SshTarget, host=HOST, port=PORT, private_key_path=Path("/keys/vast"))


@dataclass(slots=True, kw_only=True)
class Site(FakeVolumes):
    """A real installation and the scripted provider around it; no port denies."""

    parent: Path
    port: KindPort | None
    market: Market = field(default_factory=Market)
    volumes: list[Answer] = field(default_factory=lambda: [VOLUME])
    instances: list[Answer] = field(default_factory=lambda: [INSTANCE])
    attached: tuple[ResourceId, ...] = ()
    volume_orders: list[rent_orders.VolumeOrder] = field(default_factory=list)
    instance_orders: list[rent_orders.InstanceOrder] = field(default_factory=list)
    lookup: Lookup = field(default_factory=lambda: Lookup([CompleteNegative()]))
    world: World = field(default_factory=World)
    clock: FakeClock = field(default_factory=FakeClock)
    access: StateAccess = field(init=False)
    bound: Bound = field(init=False)

    def __post_init__(self) -> None:
        """Publish the installation and bind its account."""
        self.access, self.bound, _ = access_in(self.parent)

    def get_volume(self, _ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Answer the fresh volume under the label last sent for it."""
        label = self.volume_orders[-1].attempt.label if self.volume_orders else None
        info = volume(ref=VOLUME, label=label, attached_instances=self.attached)
        return ExactMatch(info)


def _send[T](orders: list[T], replies: list[Answer], order: T, /) -> ResourceId:
    orders.append(order)
    item = replies[min(len(orders), len(replies)) - 1]
    if isinstance(item, BaseException):
        raise item
    return item() if callable(item) else item


def ports_of(site: Site) -> made.DeliveryPorts:
    ready = ports_for(site.world, lambda: reach(INSTANCE))
    return DeliveryPorts(
        partial(_send, site.volume_orders, site.volumes),
        partial(_send, site.instance_orders, site.instances),
        site.lookup,
        instant_waiting(site.clock),
        lambda _created, _report: ready,
        ready.boot.reader,
        located,
        lambda proof: Resolved(site.port, proof) if site.port else None,
    )


def plan_of(site: Site, request: RentalSelection = FRESH) -> PreparedRental:
    return select_rental(site.access, selection_ports(site.market, site), request)
