#!/usr/bin/env python3
# Build readiness for each created instance from fresh, account-proven reads.
"""Endpoint, startup wait and pin reads always follow a fresh verified account."""

from dataclasses import dataclass, field, replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.readiness_deadlines import ReadinessPorts
from compute_ops.core.readiness_terms import BootstrapPorts
from compute_ops.providers.vast.narration import Narration
from compute_ops.providers.vast.rental_adapter_pending import awaited_target
from compute_ops.providers.vast.rental_adapter_recheck import seen_target
from compute_ops.providers.vast.rental_adapter_ssh import confirmed_startup
from compute_ops.providers.vast.startup_failure import StartupJudges
from compute_ops.providers.vast.volume_evidence import GuestMounts, VolumeEvidence

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.core.openssh_options import HostKeyTrust
    from compute_ops.core.rental_sighting import Sight
    from compute_ops.core.reported_terms import Report
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime


@dataclass(frozen=True, slots=True)
class Reach:
    """How one rental's instances are reached: a runner, a key and a pin reader."""

    runtime: Runtime
    key: Path
    waiting: Waiting
    runner: CommandRunner
    reader: Reader
    narration: Narration = field(default_factory=Narration)
    judges: StartupJudges = field(default_factory=StartupJudges)

    def target(
        self, resource: Resource, report: Report, waiting: Waiting | None = None
    ) -> SshTarget:
        """Read the exact instance now, on the freshly verified bound account.

        It has been seen by now, so one read that misses it is not enough: it is
        read again within ``waiting`` unless a complete listing omits it too.
        """
        run, ref = self.runtime, resource.target.identity
        limits = waiting or self.waiting
        return seen_target(run.client, self.key, ref, run.fresh, limits, report=report)

    def pending(self, resource: Resource, seen: Sight, waiting: Waiting) -> SshTarget:
        """Wait for the instance's endpoint, telling ``seen`` once a read has it."""
        ref = resource.target.identity
        told, judge = self.narration.follow(ref.native_id, waiting), self.judges.of(ref)
        return awaited_target(
            self.runtime, self.key, ref, seen, waiting, told=told, judge=judge
        )

    def ports(self, resource: Resource, report: Report) -> ReadinessPorts:
        """Return the readiness ports bound to this created instance alone."""

        def transport(path: Path, trust: HostKeyTrust) -> OpenSshTransport:
            return OpenSshTransport(path, self.runner, trust=trust)

        def now(left: float) -> SshTarget:
            limits = replace(self.waiting, timeout_seconds=left)
            return self.target(resource, report, limits)

        judge = self.judges.of(resource.target.identity)
        startup = partial(
            confirmed_startup,
            self.runtime,
            self.key,
            report=report,
            story=self.narration,
            judge=judge,
        )
        boot = BootstrapPorts(transport, startup, self.reader, lambda: judge.last)
        volumes = VolumeEvidence(self.runtime)
        guest = GuestMounts(self.runtime.root, transport)
        return ReadinessPorts(boot, self.waiting, volumes, guest, now)
