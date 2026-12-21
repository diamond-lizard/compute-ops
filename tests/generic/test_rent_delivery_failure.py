#!/usr/bin/env python3
# Check failed, unresolved and interrupted deliveries settle through cleanup once.
"""Only proven evidence deletes; unknown creations and raw error text stay put."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST, Lookup
from creation_support import status_of
from readiness_fakes import World
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import deleter, go

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_mount_identity import IdentityResult
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget

BOTH = [("instance", "4242"), ("volume", "0011")]
MISMATCH = World(identity=IdentityResult.MISMATCH)


def _leaky(_: Resource, __: Waiting) -> SshTarget:
    raise ProviderCallError(ProviderFailure(FailureCause.NETWORK), "token=SECRET")


def _stop(_: Resource, __: Waiting) -> SshTarget:
    raise KeyboardInterrupt


@pytest.mark.parametrize(
    ("target", "status"), [(_leaky, Status.FAILED), (_stop, Status.INTERRUPTED)]
)
def test_readiness_failure_cleans_up_once_without_leaking(
    tmp_path: Path, target: Callable[[Resource, Waiting], SshTarget], status: Status
) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    done = go(site, plan_of(site), replace(ports_of(site), target=target))
    assert (done.status, port.sends) == (status, BOTH)
    assert done.cleanup is not None
    assert done.cleanup.surviving == ()
    assert "SECRET" not in done.detail


def test_a_denied_account_deletes_nothing(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None, world=MISMATCH)
    done = go(site, plan_of(site))
    assert (done.status, done.cleanup) == (Status.FAILED, None)
    for text in ("AttachmentRejectedError", "nothing was deleted"):
        assert text in done.detail
    for text in ("destroy-instance vast:4242", "destroy-volume vast:0011"):
        assert text in done.detail


def test_an_unresolved_instance_is_only_reported(tmp_path: Path) -> None:
    port = deleter()
    seen = Lookup([Inconclusive.LABELS_UNAVAILABLE])
    site = Site(parent=tmp_path, port=port, instances=[LOST], lookup=seen)
    done = go(site, plan_of(site))
    assert (done.status, done.cleanup) == (Status.UNRESOLVED_INSTANCE, None)
    assert (port.calls, len(site.instance_orders), len(done.resources)) == ([], 1, 2)


def test_an_original_negative_earns_a_ticket(tmp_path: Path) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port, instances=[LOST])
    done = go(site, plan_of(site))
    assert (done.status, port.sends) == (Status.UNRESOLVED_INSTANCE, BOTH[1:])
    assert (None if done.cleanup is None else done.cleanup.ticket) is not None


def test_an_interrupted_create_stays_unresolved(tmp_path: Path) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port, instances=[KeyboardInterrupt()])
    done = go(site, plan_of(site))
    assert (done.status, port.calls, site.lookup.calls) == (Status.INTERRUPTED, [], [])
    sent = site.instance_orders[0].attempt.attempt_id
    assert status_of(site.bound, sent) is AttemptStatus.UNCLEAR


def test_an_interrupt_in_cleanup_is_not_repeated(tmp_path: Path) -> None:
    port = deleter()
    port.replies.insert(0, KeyboardInterrupt())
    site = Site(parent=tmp_path, port=port, world=MISMATCH)
    with pytest.raises(KeyboardInterrupt):
        go(site, plan_of(site))
    assert port.sends == BOTH[:1]
