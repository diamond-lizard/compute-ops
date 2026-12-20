#!/usr/bin/env python3
# Send one destruction and say what its answer proves, in the state's own terms.
"""A refusal is an answer; a lost or unreadable answer proves nothing at all."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)
from compute_ops.providers.vast.vast_instances import destroy_instance, get_instance
from compute_ops.providers.vast.vast_volumes import destroy_volume, find_volume

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_errors import VastApiError


@dataclass(frozen=True, slots=True)
class Subject:
    """One exact resource, by its state identity and its provider's number."""

    identity: ResourceId
    kind: ResourceKind
    vast_id: int


@dataclass(frozen=True, slots=True)
class Sent:
    """What one charged send showed, with any listing that corroborates it."""

    reply: Reply
    error: VastApiError | None = None
    listing: TargetCheck | None = None

    @property
    def confirmed(self) -> bool:
        """Return whether the target is proven gone, by reply or by listing."""
        absent = self.listing is not None and self.listing.presence is Presence.ABSENT
        return self.reply is Reply.DELETED or absent


def observed(client: VastClient, subject: Subject) -> TargetCheck:
    """Ask the account whether the target is listed right now."""
    if subject.kind is ResourceKind.INSTANCE:
        listed = get_instance(client, subject.vast_id) is not None
    else:
        listed = find_volume(client, subject.vast_id) is not None
    presence = Presence.LIVE if listed else Presence.ABSENT
    return TargetCheck(subject.identity, subject.kind, presence)


def send(client: VastClient, subject: Subject) -> Sent:
    """Send one destruction exactly once, never resending after any answer."""
    try:
        if subject.kind is ResourceKind.INSTANCE:
            response = destroy_instance(client, subject.vast_id)
        else:
            response = destroy_volume(client, subject.vast_id)
    except ApiStatusError as error:
        return Sent(Reply.REFUSED, error)
    except (AmbiguousOutcomeError, MalformedResponseError) as error:
        return Sent(Reply.UNKNOWN, error)
    if response.result is DestroyResult.NOT_FOUND:
        return Sent(Reply.NOT_FOUND, response.not_found)
    return Sent(Reply.DELETED)
