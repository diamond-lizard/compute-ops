#!/usr/bin/env python3
# Remember in memory which creates and deletes one delivery has put on the wire.
"""Kept off the state, so that it still answers when the state cannot be read."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import RejectionCertainty
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.create_attempt_types import Unidentified
    from compute_ops.core.deletion_port import DeletionPort, Sent, Target
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.deletion_types import Presence
    from compute_ops.providers.base.identity import ResourceKind


@dataclass(slots=True)
class Made:
    """One create request which left: its label, and the ID once one is known."""

    label: str
    identity: ResourceId | None = None


@dataclass(slots=True)
class Dispatched:
    """``creates`` is empty until a create request leaves; ``deletes`` likewise."""

    creates: dict[ResourceKind, Made] = field(default_factory=dict)
    deletes: set[ResourceKind] = field(default_factory=set)

    def create(
        self, attempt: Attempt, send: Callable[[], ResourceId | Unidentified]
    ) -> ResourceId | Unidentified:
        """Note the request just before ``send`` makes it, then any ID it gives.

        A request the provider provably rejected is forgotten: it made nothing.
        """
        made = self.creates[attempt.quote.kind] = Made(attempt.label)
        try:
            found = send()
        except ProviderCallError as error:
            self._rejected(attempt.quote.kind, error)
            raise
        if isinstance(found, ResourceId) and found.provider == attempt.provider:
            made.identity = found
        return found

    def _rejected(self, kind: ResourceKind, error: ProviderCallError) -> None:
        if error.failure.rejection is RejectionCertainty.PROVEN_REJECTED:
            del self.creates[kind]

    def identified(self, kind: ResourceKind, identity: ResourceId) -> None:
        """Keep the ID a create reply or a lookup gave."""
        if (made := self.creates.get(kind)) is not None:
            made.identity = identity

    def noted(self, unsaved: tuple[ResourceKind, ResourceId] | None) -> None:
        """Keep the ID of a create whose save did not complete."""
        if unsaved is not None:
            self.identified(*unsaved)

    def named(self) -> str:
        """Name what the rental asked for, by ID where known and by label."""
        found = []
        for kind, made in self.creates.items():
            ref = made.identity
            shown = "" if ref is None else f" {ref.provider}:{ref.native_id}"
            found.append(f"{kind.value}{shown} (label {made.label})")
        return ", ".join(found)


@dataclass(frozen=True, slots=True)
class WatchedPort:
    """A deletion port which notes each target ID, and each delete before sending."""

    port: DeletionPort
    sent: Dispatched

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Read through the wrapped port; cleanup reads proven IDs alone."""
        self.sent.identified(target.kind, target.identity)
        return self.port.observe(target, inventory=inventory)

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Read through the wrapped port."""
        return self.port.survey(instance, label)

    def send(self, target: Target) -> Sent:
        """Note the delete, then send it; a failure may still have delivered it."""
        self.sent.identified(target.kind, target.identity)
        self.sent.deletes.add(target.kind)
        return self.port.send(target)
