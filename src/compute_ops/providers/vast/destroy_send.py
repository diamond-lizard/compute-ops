#!/usr/bin/env python3
# Give the deletion core its two provider operations over the Vast wire.
"""A refusal is an answer; a lost or unreadable answer proves nothing at all."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Sent
from compute_ops.core.native_ids import native_number
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.forget_absence import instance_inventory
from compute_ops.providers.vast.instance_survey import survey_instance
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)
from compute_ops.providers.vast.vast_instances import destroy_instance, get_instance
from compute_ops.providers.vast.vast_volumes import destroy_volume
from compute_ops.providers.vast.volume_inventory import get_volume_info

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.vast.mutation_responses import DeleteResponse
    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER = "vast"


def number_of(target: Target) -> int:
    """Return the wire number of a Vast target, refusing anything else."""
    if target.identity.provider != PROVIDER:
        message = f"not a {PROVIDER} resource: {target.qualified}"
        raise ValueError(message)
    return native_number(target.identity.native_id)


def instance_presence(client: VastClient, number: int) -> Presence:
    """Read one instance; only a record carrying exactly this ID is live."""
    try:
        record = get_instance(client, number)
    except MalformedResponseError:
        return Presence.UNKNOWN
    if record is None:
        return Presence.ABSENT
    seen = record.get("id")
    exact = isinstance(seen, int) and not isinstance(seen, bool) and seen == number
    return Presence.LIVE if exact else Presence.UNKNOWN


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
        """Report presence; a volume can never be proved absent here.

        Vast's volume read has no completeness evidence, so a volume is LIVE
        when its exact ID is listed and otherwise UNKNOWN.
        """
        number = number_of(target)
        if target.kind is ResourceKind.VOLUME:
            found = get_volume_info(self.client, target.identity)
            return Presence.LIVE if isinstance(found, ExactMatch) else Presence.UNKNOWN
        if inventory:
            return instance_inventory(self.client, number)
        return instance_presence(self.client, number)

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Look for this instance's ID or label in one complete listing."""
        ref = None if instance is None else instance.identity
        return survey_instance(self.client, ref, label)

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
