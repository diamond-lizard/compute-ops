#!/usr/bin/env python3
# Script a neutral provider port for destruction and forgetting tests.
"""Answers come from a script; every call is remembered and none leaves the process."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from destroy_answers import LISTED
from destroy_support import destroy_volume
from destroy_transports import Crashing
from forget_support import agreed
from port_script_support import Surveys, Unlisted
from resource_fixtures import adopted

from compute_ops.core.deletion_port import Sent, Target
from compute_ops.core.forget_run import forget
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.confirmation import Confirmation


@dataclass(slots=True)
class Port(Surveys):
    """Answer observations and sends from a script, remembering every call.

    An acknowledgement ends a standing LIVE; scripted listings are never replaced.
    """

    seen: list[Presence]
    replies: list[Sent | Exception] = field(default_factory=list)
    looked: list[tuple[str, bool]] = field(default_factory=list)
    sent: list[Target] = field(default_factory=list)
    gone: Unlisted = field(default_factory=Unlisted)

    def __post_init__(self) -> None:
        """Note whether several answers were queued."""
        self.gone.queued = len(self.seen) > 1

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Return the next scripted presence, the last one repeating."""
        self.looked.append((target.identity.native_id, inventory))
        if inventory and self.gone.hides(target, self.seen[0]):
            return Presence.ABSENT
        return self.seen.pop(0) if len(self.seen) > 1 else self.seen[0]

    def send(self, target: Target) -> Sent:
        """Return the next scripted reply, or die as a crashed process would."""
        self.sent.append(target)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return self.gone.after(target, reply)


def at(native: str = "9", kind: ResourceKind = ResourceKind.INSTANCE) -> Target:
    """Name one exact target of the provider the test sites are bound to."""
    return Target(ResourceId("vast", native), kind)


def pending_volume(place: Site) -> None:
    """Leave volume 11 with a deletion whose only try was cut off in flight."""
    adopted(place.bound, "11", ResourceKind.VOLUME)
    with pytest.raises(RuntimeError, match="killed"):
        destroy_volume(place, Crashing([LISTED]))


def forget_absent(
    place: Site,
    kind: ResourceKind,
    native: str,
    confirmation: Confirmation | None = None,
) -> list[str]:
    """Forget one target through an observer that always reports absence."""
    agreement = agreed() if confirmation is None else confirmation
    return forget(Port([Presence.ABSENT]), place.access, at(native, kind), agreement)
