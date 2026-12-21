#!/usr/bin/env python3
# Check one paid delivery end to end on real state and scripted providers.
"""Fresh storage, then the instance, then readiness, all under the caller's writer."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import count
from creation_support import status_of
from destroy_resume_support import KindPort
from readiness_fakes import INSTANCE, VOLUME
from rent_delivery_support import Site, plan_of, ports_of
from rental_selection_market_support import selection_ports
from rental_selection_terms_support import ASK
from resource_fixtures import adopted

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_delivery import deliver
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery, DeliveryPorts
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.providers.base.identity import ResourceId


def deleter() -> KindPort:
    return KindPort([Presence.LIVE], [Sent(Reply.DELETED)] * 2)


def go(
    site: Site, plan: PreparedRental, ports: DeliveryPorts | None = None
) -> Delivery:
    with writer(site.access.root) as owner:
        sel, held = selection_ports(site.market, site), ports or ports_of(site)
        found = deliver(owner, site.access, plan, sel, held, None)
        owner.require_root(site.access.root)
    return found


def held(site: Site, reply: ResourceId) -> Callable[[], ResourceId]:
    def answer() -> ResourceId:
        with pytest.raises(WriterBusyError), writer(site.access.root):
            pass
        return reply

    return answer


def test_a_fresh_rental_is_delivered_ready_on_its_own_confirmed_volume(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=None)
    site.volumes, site.instances = [held(site, VOLUME)], [held(site, INSTANCE)]
    done = go(site, plan_of(site))
    assert done.status is Status.READY
    assert (done.readiness and done.readiness.achieved) is MountLevel.EXACT
    assert (done.readiness and done.readiness.completed_at) is not None
    assert "exact" in done.detail
    (made,), (sent,) = site.volume_orders, site.instance_orders
    assert sent.volume == VOLUME
    assert (sent.plan.volume and sent.plan.volume.attach) == VOLUME
    assert (done.volume and done.volume.target.identity) == VOLUME
    assert (done.instance and done.instance.target.identity) == INSTANCE
    for order in (made, sent):
        status = status_of(site.bound, order.attempt.attempt_id)
        assert status is AttemptStatus.CONFIRMED


def test_a_rental_without_a_volume_sends_only_the_instance(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    done = go(site, plan_of(site, ASK))
    assert done.status is Status.READY
    assert (done.volume, site.volume_orders) == (None, [])
    (sent,) = site.instance_orders
    assert sent.volume is None
    assert (done.readiness and done.readiness.achieved) is None


def test_state_changed_after_the_plan_is_never_rebaselined(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    plan = plan_of(site)
    adopted(site.bound, "99", ResourceKind.INSTANCE)
    with pytest.raises(StateError):
        go(site, plan)
    assert (site.volume_orders, count(site.bound, "attempt")) == ([], 0)
