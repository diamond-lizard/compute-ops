#!/usr/bin/env python3
# Build readiness for each created instance from fresh, account-proven reads.
"""Endpoint, startup wait and pin reads always follow a fresh verified account."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.openssh_transport import OpenSshTransport
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.readiness_deadlines import ReadinessPorts
from compute_ops.core.readiness_terms import BootstrapPorts
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.provider_inventory import (
    IdentityResult,
    VerificationLevel,
)
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.checked_target import fresh_target
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.readiness import wait_until_ready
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
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import GuestMount, VolumeInfo
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime


class _Unproven:
    def find_volume(self, _ref: ResourceId, _timeout: float) -> Inconclusive:
        return Inconclusive.FAILED_READ

    def verification_level(self, _volume: VolumeInfo) -> VerificationLevel:
        return VerificationLevel.UNSUPPORTED

    def check_mount_identity(self, _v: VolumeInfo, _m: GuestMount) -> IdentityResult:
        return IdentityResult.INCONCLUSIVE

    def observe(self, *_seen: object) -> Inconclusive:
        return Inconclusive.FAILED_READ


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

    def _startup(self, resource: Resource, access: Access, waiting: Waiting) -> None:
        if self.target(resource) != access.target:
            message = "The instance endpoint is not the one being bootstrapped"
            raise UnverifiedPinError(message)
        quiet = replace(waiting, progress=ProgressPreference(wanted=False))
        _classified(lambda: wait_until_ready(self.runtime.client, access, quiet))

    def ports(self, resource: Resource) -> ReadinessPorts:
        """Return the readiness ports bound to this created instance alone."""

        def startup(access: Access, waiting: Waiting) -> None:
            self._startup(resource, access, waiting)

        def transport(path: Path, trust: HostKeyTrust) -> OpenSshTransport:
            return OpenSshTransport(path, self.runner, trust=trust)

        boot = BootstrapPorts(transport, startup, self.reader)
        now, none = (lambda: self.target(resource)), _Unproven()
        return ReadinessPorts(boot, self.waiting, none, none, now)
