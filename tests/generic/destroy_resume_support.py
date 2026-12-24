#!/usr/bin/env python3
# Strand real interrupted deletions and resume them through a scripted port.
"""The crash is a real exception from the port; the root is real installed state."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from port_script_support import Before, Surveys, Unlisted
from resource_fixtures import adopted
from shown_support import shown

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.deletion_port import Sent, Target
    from compute_ops.core.destroy_resume_results import Result
    from compute_ops.providers.base.verified_account import VerifiedAccount

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME


@dataclass(slots=True)
class KindPort(Surveys):
    """Script observations and sends; an acknowledged instance leaves listings."""

    seen: list[Presence | BaseException]
    replies: list[Sent | BaseException | Before] = field(default_factory=list)
    calls: list[tuple[str, str, str]] = field(default_factory=list)
    gone: Unlisted = field(default_factory=Unlisted)

    def __post_init__(self) -> None:
        """Note whether several answers were queued."""
        self.gone.queued = len(self.seen) > 1

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Return the next scripted presence, the last one repeating."""
        what = "inventory" if inventory else "look"
        self.calls.append((what, target.kind.value, target.identity.native_id))
        if inventory and self.gone.hides(target, self.seen[0]):
            return Presence.ABSENT
        item = self.seen.pop(0) if len(self.seen) > 1 else self.seen[0]
        if isinstance(item, BaseException):
            raise item
        return item

    def send(self, target: Target) -> Sent:
        """Return the next scripted reply, or die before or after the request."""
        reply = self.replies.pop(0)
        if isinstance(reply, Before):
            raise reply.error
        self.calls.append(("send", target.kind.value, target.identity.native_id))
        if isinstance(reply, BaseException):
            raise reply
        return self.gone.after(target, reply)

    @property
    def sends(self) -> list[tuple[str, str]]:
        """List the kind and ID of every request that left the process."""
        return [(kind, native) for what, kind, native in self.calls if what == "send"]


def strand(
    place: Site,
    goal: Target,
    *,
    tries: int = 3,
    before: bool = False,
    record: bool = True,
) -> KindPort:
    """Destroy a recorded target and crash mid-try, leaving the try in flight."""
    if record:
        adopted(place.bound, goal.identity.native_id, goal.kind)
    crash = RuntimeError("killed")
    port = KindPort([Presence.LIVE], [Before(crash) if before else crash])
    seen = shown(place, goal.kind, goal.identity.native_id)
    with pytest.raises(RuntimeError, match="killed"):
        destroy(port, place.access, goal, seen, place.plan(tries, 7))
    return port


def resume(
    place: Site,
    port: KindPort,
    proof: VerifiedAccount | None = None,
    provider: str = "vast",
) -> tuple[Result, ...]:
    """Resume interrupted deletions under a fresh writer and a scripted resolver."""
    resolved = Resolved(port, proof or place.bound.account)
    with writer(place.access.root) as owner:
        found = {provider: resolved}
        return resume_interrupted(owner, place.access, found.get, place.naps)
