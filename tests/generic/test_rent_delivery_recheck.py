#!/usr/bin/env python3
# Check delivery rechecks after a rate wait or a volume, with make pytest.
"""A changed price, key, owner or attachment sends nothing more and never replays."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LIMITED, count
from readiness_fakes import INSTANCE, VOLUME
from rent_delivery_support import Site, plan_of
from rental_selection_support import capacity, key, offer, rate
from state_support import SECOND
from test_rent_delivery import deleter, go

from compute_ops.core.rent_delivery_types import Status
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

type Case = tuple[Callable[[Site], None], str, list[tuple[str, str]]]
SOLD = [("volume", "0011")]


def after(
    change: Callable[[], None], reply: ResourceId | None
) -> Callable[[], ResourceId]:
    def answer() -> ResourceId:
        change()
        if reply is None:
            raise LIMITED
        return reply

    return answer


def _price(site: Site) -> None:
    site.market.quote = offer(hourly_price=rate("0.5", "hour"))


def _key(site: Site) -> None:
    site.market.configured = key("b")


def _owner(site: Site) -> None:
    site.market.account = SECOND


def _users(site: Site) -> None:
    site.attached = (ResourceId("vast", "5"),)


def _room(site: Site) -> None:
    site.offered = capacity(capacity_gb=1)


CASES = [
    (_price, "changed", SOLD),
    (_key, "key changed", SOLD),
    (_owner, "provider", []),
]


@pytest.mark.parametrize("case", [*CASES, (_users, "in use", SOLD)])
def test_a_change_during_the_rate_wait_sends_nothing_more(
    tmp_path: Path, case: Case
) -> None:
    change, phrase, sends = case
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    site.instances = [after(lambda: change(site), None), INSTANCE]
    done = go(site, plan_of(site))
    assert (done.status, len(site.instance_orders)) == (Status.REFUSED, 1)
    assert phrase in done.detail
    assert (port.sends, site.clock.slept) == (sends, [10.0])


@pytest.mark.parametrize("case", [*CASES, (_users, "in use", SOLD)])
def test_a_change_after_volume_creates_no_instance(tmp_path: Path, case: Case) -> None:
    change, phrase, sends = case
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    site.volumes = [after(lambda: change(site), VOLUME)]
    done = go(site, plan_of(site))
    assert (done.status, phrase in done.detail) == (Status.FAILED, True)
    assert (site.instance_orders, count(site.bound, "attempt")) == ([], 1)
    assert port.sends == sends


def test_a_rate_window_sends_a_fresh_attempt_on_the_same_volume(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    site.instances = [after(lambda: _room(site), None), INSTANCE]
    done = go(site, plan_of(site))
    first, second = site.instance_orders
    assert done.status is Status.READY
    assert first.attempt.attempt_id != second.attempt.attempt_id
    assert (first.volume, second.volume) == (VOLUME, VOLUME)
    assert site.clock.slept == [10.0]
