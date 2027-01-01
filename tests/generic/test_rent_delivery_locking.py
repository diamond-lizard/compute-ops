#!/usr/bin/env python3
# Check the writer stays held through every stage of one paid delivery.
"""Each stage tries a second writer on the real lock file and must be refused."""

from dataclasses import replace
from typing import TYPE_CHECKING

from readiness_fakes import World
from rent_delivery_probe_support import ProbedPort, Probes
from rent_delivery_support import Site, ports_of

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_mount_identity import IdentityResult

if TYPE_CHECKING:
    from pathlib import Path


def test_the_writer_is_held_through_boot_key_mount_and_final_writes(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=None)
    probes = Probes(site)
    done = probes.deliver(ports_of(site))
    assert done.status is Status.READY
    booted, mounted = probes.events.index("ssh"), probes.events.index("mount")
    assert "ssh-keygen" in probes.events[booted:mounted]
    assert done.readiness is not None
    assert done.readiness.completed_at == probes.written[-1]


def test_the_writer_is_held_through_cleanup_retries_and_their_writes(
    tmp_path: Path,
) -> None:
    port = ProbedPort([Presence.LIVE], [Sent(Reply.DELETED), *[Sent(Reply.IN_USE)] * 3])
    world = World(identity=IdentityResult.MISMATCH)
    site = Site(parent=tmp_path, port=port, world=world)
    probes = Probes(site)
    port.during = lambda: probes.held("send")
    ports = ports_of(site)
    sleep = ports.waiting.sleep

    def napped(seconds: float) -> None:
        probes.held("nap")
        sleep(seconds)

    waiting = replace(ports.waiting, sleep=napped)
    done = probes.deliver(replace(ports, waiting=waiting))
    assert done.status is Status.FAILED
    assert port.sends == [("instance", "4242"), *[("volume", "0011")] * 3]
    assert (probes.events.count("send"), probes.events.count("nap")) == (4, 3)
    last = len(probes.events) - 1 - probes.events[::-1].index("send")
    assert "write" in probes.events[last:]
