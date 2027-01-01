#!/usr/bin/env python3
# Answer deletion reads and deletes from the scripted account, with faults.
"""Every delete request is reported to the model before the account acts on it."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from model_account import Account
from rental_model_support import Killed

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from model_ledger import Key

    from compute_ops.core.deletion_port import Target


def _key(target: Target) -> Key:
    return (target.kind.value, target.identity.native_id)


@dataclass(slots=True)
class Provider(Account):
    """The account as the deletion port sees it."""

    origin: str = "destroy"
    fault: str = ""
    sends: list[tuple[str, Key]] = field(default_factory=list)

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:  # noqa: ARG002
        """Say whether exactly this kind and ID is shown."""
        self.tick()
        if self.fault == "blind":
            return Presence.UNKNOWN
        return Presence.LIVE if _key(target) in self.visible() else Presence.ABSENT

    def survey(self, instance: Target | None, label: str) -> Presence:
        """List the instance by ID or label."""
        self.tick()
        if self.fault == "blind":
            return Presence.UNKNOWN
        shown = self.visible()
        named = any(k[0] == "instance" and self.live[k] == label for k in shown)
        held = instance is not None and _key(instance) in shown
        return Presence.LIVE if named or held else Presence.ABSENT

    def users(self, volume: Target, *, once: bool = False) -> tuple[ResourceId, ...]:  # noqa: ARG002
        """Name the shown instances attached to the volume."""
        self.tick()
        shown = self.visible()
        used = [i for i, v in self.attached.items() if v == _key(volume) and i in shown]
        return tuple(ResourceId("vast", i[1]) for i in used)

    def listed_label(self, instance: ResourceId) -> str | None:
        """Show the label of a listed instance."""
        self.tick()
        key = ("instance", instance.native_id)
        return self.live[key] if key in self.visible() else None

    def send(self, target: Target) -> Sent:
        """Take one charged request; a kill lands before it leaves or after it."""
        self.tick()
        key = _key(target)
        self.sends.append((self.origin, key))
        self.ledger.delete(self.origin, key)
        fault = self.fault
        if fault in ("before", "after"):
            self.fault = ""
        if fault == "before":
            raise Killed
        reply = self._react(key, fault)
        if fault == "after":
            raise Killed
        if reply is Reply.DELETED:
            self.ledger.acknowledged(key)
        return Sent(reply)

    def _react(self, key: Key, fault: str) -> Reply:
        if fault in ("stuck", "refused"):
            return Reply.UNKNOWN if fault == "stuck" else Reply.REFUSED
        if key not in self.live:
            return Reply.NOT_FOUND
        busy = any(v == key and i in self.live for i, v in self.attached.items())
        if busy:
            return Reply.IN_USE
        if key[0] != "instance" or fault not in ("lingers", "returns"):
            del self.live[key]
        elif fault == "returns" and key not in self.hidden:
            self.hidden.append(key)
        return Reply.DELETED
