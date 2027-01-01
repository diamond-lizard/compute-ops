#!/usr/bin/env python3
# Give the deletion core its two provider operations over the Vast wire.
"""A refusal is an answer; a lost or unreadable answer proves nothing at all."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Sent
from compute_ops.core.native_ids import native_number
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.forget_absence import instance_inventory
from compute_ops.providers.vast.instance_survey import listed_label, survey_instance
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.target_presence import (
    instance_presence,
    volume_presence,
)
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)
from compute_ops.providers.vast.vast_instances import destroy_instance
from compute_ops.providers.vast.vast_volumes import destroy_volume
from compute_ops.providers.vast.volume_inventory import volume_users

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.state.deletion_types import Presence
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.vast.mutation_responses import DeleteResponse
    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER = "vast"


def number_of(target: Target) -> int:
    """Return the wire number of a Vast target, refusing anything else."""
    if target.identity.provider != PROVIDER:
        message = f"not a {PROVIDER} resource: {target.qualified}"
        raise ValueError(message)
    return native_number(target.identity.native_id)


def send_once(client: VastClient, kind: ResourceKind, number: int) -> DeleteResponse:
    """Send exactly one destroy request of the right kind."""
    if kind is ResourceKind.INSTANCE:
        return destroy_instance(client, number)
    return destroy_volume(client, number)


@dataclass(frozen=True, slots=True)
class VastDeletionPort:
    """Observe and destroy exact Vast targets, one request per send."""

    client: VastClient

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Report presence; a volume read is always the whole volume listing."""
        number = number_of(target)
        if target.kind is ResourceKind.VOLUME:
            return volume_presence(self.client, target)
        if inventory:
            return instance_inventory(self.client, number)
        return instance_presence(self.client, number)

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Look for this instance's ID or label in one complete listing."""
        ref = None if instance is None else instance.identity
        return survey_instance(self.client, ref, label)

    def users(self, volume: Target, *, once: bool = False) -> tuple[ResourceId, ...]:
        """Join the volume's own list with the instances which name it."""
        client = self.client.without_retries() if once else self.client
        return volume_users(client, volume.identity)

    def listed_label(self, instance: ResourceId) -> str | None:
        """Read the label from one complete instance listing."""
        return listed_label(self.client, instance)

    def send(self, target: Target) -> Sent:
        """Send one destruction exactly once, never resending after any answer."""
        number = number_of(target)
        try:
            response = send_once(self.client, target.kind, number)
        except ApiStatusError as error:
            return Sent(Reply.REFUSED, error)
        except (AmbiguousOutcomeError, MalformedResponseError) as error:
            return Sent(Reply.UNKNOWN, error)
        if response.result is DestroyResult.NOT_FOUND:
            return Sent(Reply.NOT_FOUND, response.not_found)
        return Sent(Reply.DELETED)
