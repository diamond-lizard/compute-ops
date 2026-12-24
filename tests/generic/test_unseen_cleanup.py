#!/usr/bin/env python3
# Check failed-rental cleanup of an instance that no listing shows.
"""A real delivery on real state; readiness and the provider port are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_resume_support import KindPort
from rent_delivery_support import Site, plan_of, ports_of
from sighting_support import seen_ids, unseen
from test_rent_delivery import go

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import NoReturn

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rental_sighting import Sight
    from compute_ops.core.state.resources import Resource

MACHINE, DISK = ("instance", "4242"), ("volume", "0011")


class Hidden(KindPort):
    """The instance is never listed; its volume is."""

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Record the read and hide the instance."""
        super().observe(target, inventory=inventory)
        volume = target.kind is ResourceKind.VOLUME
        return Presence.LIVE if volume else Presence.ABSENT


def never_ready(*, sighted: bool) -> Callable[..., NoReturn]:
    def target(found: Resource, seen: Sight, _: object) -> NoReturn:
        if sighted:
            seen()
        raise InstanceNeverReadyError(found.target.identity, 1.0, "not visible")

    return target


def fail(tmp_path: Path, port: KindPort, *, sighted: bool = False) -> Delivery:
    place = Site(parent=tmp_path, port=port)
    ports = replace(ports_of(place), target=never_ready(sighted=sighted))
    done = go(place, plan_of(place), ports)
    assert done.status is Status.FAILED
    assert unseen(place.access.root) == ([] if sighted else ["4242"])
    assert seen_ids(place.access.root) == (["4242"] if sighted else [])
    return done


@pytest.mark.parametrize("reply", [Reply.DELETED, Reply.NOT_FOUND])
def test_an_unlisted_unseen_instance_is_sent_to_and_keeps_its_volume(
    tmp_path: Path, reply: Reply
) -> None:
    port = Hidden([Presence.ABSENT], [Sent(reply)] * 9)
    done = fail(tmp_path, port)
    assert set(port.sends) == {MACHINE}
    assert (len(port.sends) == 1) is (reply is Reply.DELETED)
    assert "never shown" in done.detail


def test_an_unknown_read_sends_nothing(tmp_path: Path) -> None:
    port = KindPort([Presence.UNKNOWN])
    done = fail(tmp_path, port)
    assert port.sends == []
    for phrase in ("could not be read", "never shown instance vast:4242 (label "):
        assert phrase in done.detail
    assert "accepted " in done.detail


def test_an_unlisted_seen_instance_is_sent_to_before_it_counts_as_gone(
    tmp_path: Path,
) -> None:
    port = Hidden([Presence.ABSENT], [Sent(Reply.DELETED)] * 2)
    fail(tmp_path, port, sighted=True)
    assert port.sends == [MACHINE, DISK]
