#!/usr/bin/env python3
# Bound one readiness stage, and name the evidence sources whose probes it bounds.
"""A stage's own budget, and the injected read-only ports inside it."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.checked_evidence import PinEvidence
    from compute_ops.core.readiness_terms import BootstrapPorts
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import (
        GuestMount,
        VerificationLevel,
        VolumeInfo,
    )
    from compute_ops.providers.base.provider_mount_identity import IdentityResult
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.ssh_target import SshTarget


class VolumeObserver(Protocol):
    """Read-only provider evidence about one volume."""

    def find_volume(self, ref: ResourceId, timeout: float) -> LookupResult[VolumeInfo]:
        """Look the volume up by identity within ``timeout`` seconds."""

    def verification_level(self, volume: VolumeInfo) -> VerificationLevel:
        """Declare the strongest evidence the provider supports for it."""

    def check_mount_identity(
        self, volume: VolumeInfo, mount: GuestMount
    ) -> IdentityResult:
        """Compare the guest mount with the volume's identity."""


class GuestObserver(Protocol):
    """Reads a guest's mounts, only through the strict pinned connection."""

    def observe(
        self, target: SshTarget, pin: PinEvidence, mount_path: str, timeout: float
    ) -> LookupResult[GuestMount]:
        """Read the mount table once, trusting only ``pin`` for ``target``."""


type GuestLook = Callable[[float], LookupResult[GuestMount]]


@dataclass(frozen=True, slots=True)
class ReadinessPorts:
    """Everything injected: bootstrap, time, evidence and the endpoint right now."""

    boot: BootstrapPorts
    waiting: Waiting
    volumes: VolumeObserver
    guest: GuestObserver
    resolve: Callable[[float], SshTarget]  # given the seconds it may take


@dataclass(slots=True)
class Deadline:
    """One stage's budget, counted from the moment it is created."""

    seconds: float
    clock: Callable[[], float]
    started: float = field(init=False)

    def __post_init__(self) -> None:
        """Start counting now."""
        self.started = self.clock()

    def remaining(self) -> float:
        """Return what is left, never below zero."""
        return max(0.0, self.seconds - (self.clock() - self.started))

    def expired(self) -> bool:
        """Return whether the budget is spent."""
        return self.remaining() <= 0.0


def timely[T](deadline: Deadline, probe: Callable[[float], T]) -> T | None:
    """Run ``probe`` with the time left, or return None when none is left.

    A probe is never started after the deadline, and an answer that arrives after
    it is discarded rather than accepted.
    """
    left = deadline.remaining()
    if left <= 0.0:
        return None
    answer = probe(left)
    return None if deadline.expired() else answer
