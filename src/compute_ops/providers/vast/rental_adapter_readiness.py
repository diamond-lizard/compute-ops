#!/usr/bin/env python3
# Build readiness for each created instance from fresh, account-proven reads.
"""Endpoint, startup wait and pin reads always follow a fresh verified account."""

from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.readiness_deadlines import Deadline, ReadinessPorts
from compute_ops.core.readiness_terms import BootstrapPorts
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.checked_target import fresh_target
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.readiness import wait_until_ready
from compute_ops.providers.vast.rental_adapter_startup import (
    Unproven,
    pending_target,
    wait_for_target,
)
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.core.instance_access import Access
    from compute_ops.core.openssh_options import HostKeyTrust
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime


def _classified[T](read: Callable[[], T]) -> T:
    """Turn expected provider read failures into errors cleanup understands."""
    try:
        return read()
    except VastApiError as error:
        message = "the provider could not be read for readiness"
        raise ProviderCallError(error.provider_failure, message) from None
    except InstanceAbsentError:
        message = "the provider no longer lists the instance"
        raise UnverifiedPinError(message) from None


@dataclass(frozen=True, slots=True)
class Reach:
    """How one rental's instances are reached: a runner, a key and a pin reader."""

    runtime: Runtime
    key: Path
    waiting: Waiting
    runner: CommandRunner
    reader: Reader

    def target(self, resource: Resource) -> SshTarget:
        """Read the exact instance now, on the freshly verified bound account."""
        run, ref = self.runtime, resource.target.identity
        return _classified(lambda: fresh_target(run.client, self.key, ref, run.fresh()))

    def pending(self, resource: Resource, waiting: Waiting) -> SshTarget:
        """Wait inside ``waiting`` for the exact instance to report its endpoint."""
        rt, ref, key = self.runtime, resource.target.identity, self.key

        def look() -> SshTarget | None:
            return _classified(lambda: pending_target(rt.client, key, ref, rt.fresh()))

        return wait_for_target(look, ref, waiting)

    def _startup(self, resource: Resource, access: Access, waiting: Waiting) -> None:
        stage = Deadline(waiting.timeout_seconds, waiting.clock)
        if self.target(resource) != access.target:
            message = "The instance endpoint is not the one being bootstrapped"
            raise UnverifiedPinError(message)
        left = stage.remaining()
        if left <= 0:
            detail = "the endpoint check used the whole startup budget"
            raise InstanceNeverReadyError(access.instance, stage.seconds, detail)
        quiet = replace(waiting, progress=ProgressPreference(wanted=False))
        wait = replace(quiet, timeout_seconds=left)
        _classified(lambda: wait_until_ready(self.runtime.client, access, wait))

    def ports(self, resource: Resource) -> ReadinessPorts:
        """Return the readiness ports bound to this created instance alone."""

        def transport(path: Path, trust: HostKeyTrust) -> OpenSshTransport:
            return OpenSshTransport(path, self.runner, trust=trust)

        boot = BootstrapPorts(transport, partial(self._startup, resource), self.reader)
        now, none = (lambda: self.target(resource)), Unproven()
        return ReadinessPorts(boot, self.waiting, none, none, now)
