#!/usr/bin/env python3
# Check that an unproven volume rate limit is only looked up, with make pytest.
"""Without proof of rejection the create may have landed, so it is never resent."""

from typing import TYPE_CHECKING, Never

from create_attempt_support import Lookup, count, exact, failed
from creation_support import status_of
from readiness_fakes import VOLUME
from rent_delivery_support import Site, plan_of
from test_rent_delivery import deleter, go

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause

if TYPE_CHECKING:
    from pathlib import Path

UNPROVEN = failed(FailureCause.RATE_LIMIT)


def test_an_unproven_volume_rate_limit_stays_unresolved(tmp_path: Path) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    at_send: list[object] = []

    def limited() -> Never:
        at_send.extend((list(site.market.calls), list(site.asked)))
        raise UNPROVEN

    site.volumes = [limited, VOLUME]
    done = go(site, plan_of(site))
    (sent,) = site.volume_orders
    assert done.status is Status.UNRESOLVED_VOLUME
    assert set(site.lookup.calls) == {(ResourceKind.VOLUME, sent.attempt.label)}
    assert status_of(site.bound, sent.attempt.attempt_id) is AttemptStatus.UNCLEAR
    assert count(site.bound, "attempt") == 1
    assert (site.instance_orders, port.sends) == ([], [])
    assert at_send == [site.market.calls, site.asked]


def test_an_unproven_volume_rate_limit_that_landed_is_adopted(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    site.lookup = Lookup([exact(VOLUME.native_id)])
    site.volumes = [UNPROVEN, VOLUME]
    done = go(site, plan_of(site))
    (made,), (sent,) = site.volume_orders, site.instance_orders
    assert site.lookup.calls == [(ResourceKind.VOLUME, made.attempt.label)]
    assert (done.status, sent.volume) == (Status.READY, VOLUME)
    assert (done.volume and done.volume.target.identity) == VOLUME
    status = status_of(site.bound, made.attempt.attempt_id)
    assert status is AttemptStatus.CONFIRMED
