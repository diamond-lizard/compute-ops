#!/usr/bin/env python3
# Check which proven volume rate limits a delivery repeats, with make pytest.
"""Only a proven rate rejection on unchanged terms sends a second volume create."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LIMITED, count
from creation_support import status_of
from readiness_fakes import VOLUME
from rent_delivery_support import Site, plan_of
from rental_selection_support import capacity, key, offer, rate
from state_support import ACCOUNT
from test_rent_delivery import deleter, go
from test_rent_delivery_recheck import after

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path

CHANGES = {
    "price": ("quote", offer(hourly_price=rate("0.5", "hour")), "instance quote"),
    "key": ("configured", key("b"), "key changed"),
    "owner": ("account", replace(ACCOUNT, account_id="0002:x"), "account differs"),
    "room": ("offered", capacity(capacity_gb=1), "changed (capacity_gb)"),
    "rate": ("offered", capacity(storage_rate=rate("1", "GB/month")), "(storage_rate)"),
}


def states(site: Site) -> list[AttemptStatus]:
    return [
        status_of(site.bound, order.attempt.attempt_id) for order in site.volume_orders
    ]


@pytest.mark.parametrize("spare", [1, 0], ids=["then success", "up to the limit"])
def test_proven_volume_rate_limits_continue_only_within_the_limit(
    tmp_path: Path, spare: int
) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    plan = plan_of(site)
    limit = plan.policy.create_limit
    assert limit > 1
    site.volumes = [*[LIMITED] * (limit - spare), VOLUME]
    done = go(site, plan)
    assert done.status is (Status.READY if spare else Status.REFUSED)
    sent = [order.attempt for order in site.volume_orders]
    assert len({attempt.attempt_id for attempt in sent}) == limit
    assert len({attempt.label for attempt in sent}) == limit
    abandoned = [AttemptStatus.ABANDONED] * (limit - spare)
    ended = abandoned + [AttemptStatus.CONFIRMED] * spare
    assert (states(site), len(site.instance_orders)) == (ended, spare)
    assert (port.sends, count(site.bound, "attempt")) == ([], limit + spare)
    assert site.clock.slept == [10.0] * (limit - 1)


@pytest.mark.parametrize("case", CHANGES.values(), ids=CHANGES)
def test_a_change_during_the_volume_rate_wait_sends_nothing_more(
    tmp_path: Path, case: tuple[str, object, str]
) -> None:
    name, value, phrase = case
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    target = site if name == "offered" else site.market
    site.volumes = [after(partial(setattr, target, name, value), None), VOLUME]
    done = go(site, plan_of(site))
    assert (done.status, phrase in done.detail) == (Status.REFUSED, True)
    assert (len(site.volume_orders), site.instance_orders) == (1, [])
    assert states(site) == [AttemptStatus.ABANDONED]
    assert count(site.bound, "attempt") == 1
    assert (port.sends, site.clock.slept) == ([], [10.0])
