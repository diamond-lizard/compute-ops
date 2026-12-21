#!/usr/bin/env python3
# Script provider sources for account-wide inventory tests.
"""Every source records its calls; nothing here reaches a network or credential."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_types import InventoryBatch, InventorySource
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
    from compute_ops.providers.base.verified_account import VerifiedAccount

type Answer[T] = InventoryBatch[T] | ProviderCallError


def deliver[T](answer: Answer[T]) -> InventoryBatch[T]:
    """Raise a scripted provider error or hand back the scripted batch."""
    if isinstance(answer, ProviderCallError):
        raise answer
    return answer


@dataclass(slots=True)
class Script:
    """One provider's scripted answers, call log and optional listing-time hook."""

    name: str
    proof: VerifiedAccount | ProviderFailure
    instances: Answer[InstanceInfo] = field(
        default_factory=lambda: InventoryBatch((), complete=True)
    )
    volumes: Answer[VolumeInfo] | None = None
    during: Callable[[], object] | None = None
    calls: list[str] = field(default_factory=list)

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Answer the identity check."""
        self.calls.append("access")
        return self.proof

    def list_instances(self) -> InventoryBatch[InstanceInfo]:
        """Run the hook, if any, then answer the instance listing."""
        self.calls.append("instances")
        if self.during is not None:
            self.during()
        return deliver(self.instances)

    def list_volumes(self) -> InventoryBatch[VolumeInfo]:
        """Answer the volume listing; absent scripts never reach this."""
        self.calls.append("volumes")
        assert self.volumes is not None
        return deliver(self.volumes)

    def source(self) -> InventorySource:
        """Compose the port, leaving volumes unsupported when unscripted."""
        volumes = None if self.volumes is None else self.list_volumes
        return InventorySource(
            self.name, self.check_access, self.list_instances, volumes
        )
