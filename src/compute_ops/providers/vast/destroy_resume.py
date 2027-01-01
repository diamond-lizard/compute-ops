#!/usr/bin/env python3
# Compose the Vast wire with the private pre-rent deletion resume; no entry point.
"""Only Vast deletions resolve here, paired with the proof the caller verified."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.destroy_send import PROVIDER, VastDeletionPort
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.deletion_port import Sent, Target
    from compute_ops.core.destroy_resume_results import Resolver, Result
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class ResumePort:
    """The Vast port for resuming: a read that fails is unknown, never a refusal.

    Sends and their refusals are untouched, and the explicit destroy path keeps
    using the plain port, so its behaviour does not change.
    """

    inner: VastDeletionPort

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Read through the plain port, turning any failed read into UNKNOWN."""
        try:
            return self.inner.observe(target, inventory=inventory)
        except VastApiError:
            return Presence.UNKNOWN

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Survey through the plain port, which already answers a failed read."""
        return self.inner.survey(instance, label)

    def users(self, volume: Target, *, once: bool = False) -> tuple[ResourceId, ...]:
        """Read through the plain port, which never raises for a failed read."""
        return self.inner.users(volume, once=once)

    def listed_label(self, instance: ResourceId) -> str | None:
        """Read through the plain port, which never raises for a failed read."""
        return self.inner.listed_label(instance)

    def send(self, target: Target) -> Sent:
        """Send once through the plain port."""
        return self.inner.send(target)


def vast_resolver(client: VastClient, proof: VerifiedAccount) -> Resolver:
    """Resolve the Vast provider alone; any other provider is unavailable."""
    port = ResumePort(VastDeletionPort(client))
    resolved = Resolved(port, proof, (VastApiError,))

    def resolve(provider: str) -> Resolved | None:
        return resolved if provider == PROVIDER else None

    return resolve


def resume_vast_deletions(
    client: VastClient,
    owner: WriterLock,
    access: StateAccess,
    proof: VerifiedAccount,
    sleep: Callable[[float], None],
) -> tuple[Result, ...]:
    """Resume interrupted Vast deletions under the caller's writer and proof."""
    return resume_interrupted(owner, access, vast_resolver(client, proof), sleep)
