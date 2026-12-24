#!/usr/bin/env python3
# Script the listing reads which follow an acknowledged instance delete.
"""The acknowledgement changes nothing by itself: each listing read is scripted."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from destroy_resume_support import INSTANCE, KindPort
from port_script_support import Unlisted
from state_fixtures import viewed

from compute_ops.core.deletion_port import Sent, Target
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from destroy_support import Site

LIVE, ABSENT, UNKNOWN = Presence.LIVE, Presence.ABSENT, Presence.UNKNOWN
ACK = Sent(Reply.DELETED)
SEND = ("instance", "9")


@dataclass
class Listings(KindPort):
    """Instance listings come from ``listings``; every other read from ``seen``."""

    listings: list[Presence | BaseException] = field(default_factory=lambda: [LIVE])

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Record the read; the last scripted listing repeats."""
        if not inventory or target.kind is not INSTANCE:
            return super().observe(target, inventory=inventory)
        self.calls.append(("inventory", target.kind.value, target.identity.native_id))
        script = self.listings
        item = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(item, BaseException):
            raise item
        return item

    @property
    def reads(self) -> int:
        """Count the instance listings read."""
        return sum(call[:2] == ("inventory", "instance") for call in self.calls)


def acknowledging(*listings: Presence | BaseException) -> Listings:
    """Keep the target live, acknowledge one delete and script its listings."""
    kept = Unlisted(lingers=True)
    return Listings([LIVE], [ACK], gone=kept, listings=list(listings))


def saved(place: Site) -> list[tuple[str, str | None, int]]:
    """Read each deletion's outcome, its last reply and its recorded limit."""
    with viewed(place.bound.root) as db:
        rows = db.execute(
            "SELECT d.outcome, t.reason_code, d.max_tries FROM deletion d "
            "JOIN delete_try t USING (delete_id) ORDER BY t.charged_at"
        )
        return [(row[0], row[1], row[2]) for row in rows]
