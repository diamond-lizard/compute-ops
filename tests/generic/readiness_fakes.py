#!/usr/bin/env python3
# Script the provider, guest and clock ports a readiness test drives.
"""One scripted volume provider and guest, spending only fake time."""

from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from fake_openssh import FakeOpenSsh
from fake_waiting import FakeClock, instant_waiting
from state_support import ACCOUNT

from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.readiness_deadlines import ReadinessPorts
from compute_ops.core.readiness_terms import BootstrapPorts
from compute_ops.core.ssh_fingerprints import KeygenReader
from compute_ops.providers.base import provider_inventory as pi
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_mount_identity import IdentityResult
from compute_ops.providers.base.provider_observation import ExactMatch, LookupResult

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.checked_evidence import PinEvidence
    from compute_ops.core.instance_access import Access
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget

VOLUME, OTHER = ResourceId(ACCOUNT.provider, "0011"), ResourceId("vast", "0012")
INSTANCE = ResourceId(ACCOUNT.provider, "4242")
EXACT, MATCH = pi.VerificationLevel.EXACT_IDENTITY, IdentityResult.MATCH
FOUND = ExactMatch(pi.GuestMount(path=PurePosixPath("/data dir"), source="/dev/sdb"))
BASE = pi.VolumeInfo(
    ref=VOLUME, label=None, state=None, size_gb=None, attached_instances=(), extras={}
)


@dataclass
class World:
    """A scripted provider and guest: each spends fake time and records its probes."""

    clock: FakeClock = field(default_factory=FakeClock)
    ref: ResourceId | None = None
    attached: tuple[ResourceId, ...] | None = (INSTANCE,)
    level: pi.VerificationLevel = EXACT
    identity: IdentityResult = MATCH
    answer: LookupResult[pi.GuestMount] = FOUND
    cost: float = 0.0
    stall: float = 0.0
    fake: FakeOpenSsh = field(default_factory=FakeOpenSsh)
    on_identity: Callable[[], None] = field(default_factory=lambda: lambda: None)
    timeouts: list[float] = field(default_factory=list)
    waits: list[float] = field(default_factory=list)
    seen: list[tuple[SshTarget, PinEvidence, str, float]] = field(default_factory=list)

    def find_volume(
        self, ref: ResourceId, timeout: float
    ) -> LookupResult[pi.VolumeInfo]:
        """Record the probe, spend its time, and answer as scripted."""
        self.timeouts.append(timeout)
        self.clock.now += self.cost
        info = replace(BASE, ref=self.ref or ref, attached_instances=self.attached)
        return ExactMatch(info)

    def verification_level(self, _volume: pi.VolumeInfo) -> pi.VerificationLevel:
        """Declare the scripted level."""
        return self.level

    def check_mount_identity(
        self, _volume: pi.VolumeInfo, _mount: pi.GuestMount
    ) -> IdentityResult:
        """Run the scripted side effect, then answer the scripted identity."""
        self.on_identity()
        return self.identity

    def observe(
        self, target: SshTarget, pin: PinEvidence, mount_path: str, timeout: float
    ) -> LookupResult[pi.GuestMount]:
        """Record the read, its target, pin, path and time; answer as scripted."""
        self.seen.append((target, pin, mount_path, timeout))
        return self.answer


def ports_for(world: World, resolve: Callable[[], SshTarget]) -> ReadinessPorts:
    """Wire first-use ssh over the fake; every other port is the world."""

    def startup(access: Access, waiting: Waiting) -> None:
        world.waits.append(waiting.timeout_seconds)
        world.clock.now += world.stall
        access.transport.probe(access.target)

    boot = BootstrapPorts(
        lambda path, trust: OpenSshTransport(path, world.fake, trust=trust),
        startup,
        KeygenReader(world.fake),
    )
    waiting, now = instant_waiting(world.clock), lambda _: resolve()
    return ReadinessPorts(boot, waiting, world, world, now)
