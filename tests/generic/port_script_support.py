#!/usr/bin/env python3
# Imported by the scripted ports: a crash before a send, and listing truth after it.
"""An acknowledged instance leaves the listing; other reads are as scripted."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Sent, Target
    from compute_ops.providers.base.identity import ResourceId


class Surveys:
    """A scripted port whose complete listing shows no instance."""

    __slots__ = ()

    def survey(self, instance: Target | None, label: str) -> Presence:  # noqa: ARG002
        """Answer a complete listing with neither the ID nor the label."""
        return Presence.ABSENT

    def users(
        self,
        volume: Target,  # noqa: ARG002
        *,
        once: bool = False,  # noqa: ARG002
    ) -> tuple[ResourceId, ...]:
        """Answer that no volume lists a user."""
        return ()

    def listed_label(self, instance: ResourceId) -> str | None:  # noqa: ARG002
        """Answer that no listing shows a label for it."""
        return None


@dataclass(frozen=True, slots=True)
class Before:
    """A crash that happens before the request leaves the process."""

    error: BaseException


@dataclass(slots=True)
class Unlisted:
    """What the provider no longer lists; ``lingers`` keeps listing it."""

    lingers: bool = False
    targets: set[Target] = field(default_factory=set)
    queued: bool = False

    def hides(self, target: Target, head: object) -> bool:
        """Say whether a listing read must omit this target instead of ``head``.

        Only a port given one standing LIVE, meaning that the resource exists,
        has that ended by an acknowledgement. Every other scripted answer,
        exceptions included, reaches the caller.
        """
        unqueued = head is Presence.LIVE and not self.queued
        return unqueued and target in self.targets

    def after(self, target: Target, sent: Sent) -> Sent:
        """Drop an acknowledged instance and return the reply unchanged."""
        instance = target.kind is ResourceKind.INSTANCE
        if instance and sent.reply is Reply.DELETED and not self.lingers:
            self.targets.add(target)
        return sent
