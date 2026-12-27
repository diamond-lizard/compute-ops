#!/usr/bin/env python3
# Build readiness for each created instance from fresh, account-proven reads.
"""Endpoint, startup wait and pin reads always follow a fresh verified account."""

from dataclasses import dataclass, field, replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.readiness_deadlines import Deadline, ReadinessPorts
from compute_ops.core.readiness_terms import BootstrapPorts
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.classified_reads import classified
from compute_ops.providers.vast.narration import Narration
from compute_ops.providers.vast.readiness import wait_until_ready
from compute_ops.providers.vast.rental_adapter_startup import Unproven, pending_target
from compute_ops.providers.vast.startup_wait import seen_target, wait_for_target

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.core.instance_access import Access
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
        rt, ref, key = self.runtime, resource.target.identity, self.key

        told = self.narration.follow(ref.native_id, waiting)

        def look() -> SshTarget | None:
            return classified(
                lambda: pending_target(rt.client, key, ref, rt.fresh(), seen, told=told)
            )

        return wait_for_target(look, ref, waiting)

    def _startup(
        self, resource: Resource, report: Report, access: Access, waiting: Waiting
    ) -> None:
        stage = Deadline(waiting.timeout_seconds, waiting.clock)
        if self.target(resource, report, waiting) != access.target:
            message = "The instance endpoint is not the one being bootstrapped"
            raise UnverifiedPinError(message)
        left = stage.remaining()
        if left <= 0:
            detail = "the endpoint check used the whole startup budget"
            raise InstanceNeverReadyError(access.instance, stage.seconds, detail)
        wait, story = replace(waiting, timeout_seconds=left), self.narration
        client = self.runtime.client
        classified(lambda: wait_until_ready(client, access, wait, report, story))

    def ports(self, resource: Resource, report: Report) -> ReadinessPorts:
        """Return the readiness ports bound to this created instance alone."""

        def transport(path: Path, trust: HostKeyTrust) -> OpenSshTransport:
            return OpenSshTransport(path, self.runner, trust=trust)

        def now(left: float) -> SshTarget:
            limits = replace(self.waiting, timeout_seconds=left)
            return self.target(resource, report, limits)

        startup = partial(self._startup, resource, report)
        boot = BootstrapPorts(transport, startup, self.reader)
        none = Unproven()
        return ReadinessPorts(boot, self.waiting, none, none, now)
