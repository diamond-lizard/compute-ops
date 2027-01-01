#!/usr/bin/env python3
# Answer cleanup reads and deletes from kind-qualified provider truth, with pytest.
"""A semantic fake: a busy volume stays, the instance may hide from label lookups."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from rental_model_support import Killed

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.resources import Target as Found
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.base.provider_observation import LookupResult

type Key = tuple[str, str]


@dataclass(slots=True)
class World:
    """What the account really holds, and when its label lookups can see it."""

    live: set[Key]
    show: str
    occupied: bool
    kills: list[str]
    sends: list[Key] = field(default_factory=list)
    reads: list[tuple[Key, bool]] = field(default_factory=list)
    volume_sends: int = 0

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Report exactly this kind and ID, and remember it was read first."""
        key = (target.kind.value, target.identity.native_id)
        self.reads.append((key, inventory))
        return Presence.LIVE if key in self.live else Presence.ABSENT

    def survey(self, instance: Target | None, label: str) -> Presence:  # noqa: ARG002
        """List the instance exactly while the account holds it."""
        held = instance is not None and ("instance", instance.identity.native_id)
        return Presence.LIVE if held in self.live else Presence.ABSENT

    def users(
        self,
        volume: Target,  # noqa: ARG002
        *,
        once: bool = False,  # noqa: ARG002
    ) -> tuple[ResourceId, ...]:
        """List no user of any volume."""
        return ()

    def listed_label(self, instance: ResourceId) -> str | None:  # noqa: ARG002
        """Show no label for any instance."""
        return None

    def send(self, target: Target) -> Sent:
        """Take one request; a kill lands before it leaves or after it acted."""
        key = (target.kind.value, target.identity.native_id)
        kill = self.kills.pop(0) if self.kills else ""
        if kill == "before":
            raise Killed
        assert (key, False) in self.reads, "request sent without a prior read"
        self.sends.append(key)
        self.volume_sends += key[0] == "volume"
        reply = self.react(key)
        if kill == "after":
            raise Killed
        return Sent(reply)

    def react(self, key: Key) -> Reply:
        """Delete a live target; a volume with an occupant answers in use."""
        if key not in self.live:
            return Reply.NOT_FOUND
        attached = any(kind == "instance" for kind, _ in self.live)
        if key[0] == "volume" and (self.occupied or attached):
            return Reply.IN_USE
        self.live.discard(key)
        return Reply.DELETED

    def look(self, kind: ResourceKind, label: str) -> LookupResult[Found]:
        """Find the instance only once its visibility rule allows it."""
        shown = {"now": True, "after": self.volume_sends > 0, "never": False}
        native = next((n for k, n in self.live if k == "instance"), None)
        if native is None or not shown[self.show] or kind is not ResourceKind.INSTANCE:
            return CompleteNegative()
        return ExactMatch(Found(ResourceId("vast", native), kind, label))
