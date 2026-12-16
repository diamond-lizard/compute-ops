#!/usr/bin/env python3
# Send one destruction and say what its answer proves, in the state's own terms.
"""A refusal is an answer; a lost or unreadable answer proves nothing at all."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.identity import ResourceId, ResourceKind
from vast_engine.retry_errors import AmbiguousOutcomeError
from vast_engine.state.delete_evidence import Reply
from vast_engine.state.deletion_types import Presence, TargetCheck
from vast_engine.vast_errors import ApiStatusError, MalformedResponseError
from vast_engine.vast_instances import destroy_instance, get_instance
from vast_engine.vast_volumes import destroy_volume, find_volume

if TYPE_CHECKING:
    from vast_engine.vast_client import VastClient
    from vast_engine.vast_errors import VastApiError

NOT_FOUND_STATUS = 404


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
            destroy_instance(client, subject.vast_id)
        else:
            destroy_volume(client, subject.vast_id)
    except ApiStatusError as error:
        gone = error.status == NOT_FOUND_STATUS
        return Sent(Reply.NOT_FOUND if gone else Reply.REFUSED, error)
    except (AmbiguousOutcomeError, MalformedResponseError) as error:
        return Sent(Reply.UNKNOWN, error)
    return Sent(Reply.DELETED)
