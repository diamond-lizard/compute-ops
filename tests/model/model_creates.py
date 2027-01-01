#!/usr/bin/env python3
# Answer the creates of the scripted account, in every way one can end.
"""Every create which leaves is reported to the model before it is answered."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from create_attempt_support import failed
from model_world import World
from rental_model_support import Killed

from compute_ops.core.create_attempt_types import Claimed
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import CreateSend
    from compute_ops.core.state.attempts import Attempt


@dataclass(slots=True)
class Creating(World):
    """The account as a create request meets it."""

    def sender(self, reply: str, volume: ResourceId | None = None) -> CreateSend:
        """Answer one create: confirmed, refused, lost in various ways or killed."""
        return partial(self._create, reply, volume)

    def _create(
        self, reply: str, volume: ResourceId | None, attempt: Attempt, /
    ) -> ResourceId | Claimed:
        self.tick()
        self.ledger.create(attempt.label)
        if reply == "refused":
            raise failed(FailureCause.OTHER, proven=True)
        machine = attempt.quote.kind is ResourceKind.INSTANCE
        # A volume reply only claims an ID, which a listing has to prove.
        if not (machine and reply in ("ok", "ok-unlisted")):
            self.ledger.uncertain.add(attempt.label)
        if reply == "lost-never":
            raise failed(FailureCause.NETWORK)
        hidden = reply in ("ok-unlisted", "lost-hidden", "killed")
        key = self.make(attempt.quote.kind, attempt.label, hidden=hidden)
        self.ledger.rented.add(key)
        if machine and reply == "ok-unlisted":
            self.replied.add(key)
        if volume is not None:
            self.attached[key] = ("volume", volume.native_id)
        if reply == "killed":
            raise Killed
        if reply.startswith("lost"):
            raise failed(FailureCause.NETWORK)
        return ResourceId("vast", key[1]) if machine else Claimed(key[1])
