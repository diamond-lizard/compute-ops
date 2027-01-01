#!/usr/bin/env python3
# Imported through compute_ops.core.preview_local: what a preview's read returned.
"""Plain facts about one target, compared again before anything is sent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.terms import InstanceTerms

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.destroy_recovery_preview import Progress
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


@dataclass(frozen=True, slots=True)
class Recorded:
    """The label, accepted quote, pending deletion and recovery on record.

    ``identity``, ``kind`` and ``account_id`` name the exact target and verified
    account the read was made for, so an answer to it authorises nothing else.
    ``recovery`` is the pending restoration recovery's current stamp, read with
    ``observed``, or None; ``progress`` is the pending deletion's spent budget.
    ``unseen`` holds never-shown instances: the target itself while it is pending,
    or for a volume those it was attached to. ``sees_every_instance`` is the
    account proof's; it is not one of the compared facts.
    """

    observed: Stamp
    label: str | None
    quote: Quote | None
    identity: ResourceId
    kind: ResourceKind
    account_id: str
    recovery: Stamp | None = None
    progress: Progress | None = None
    unseen: tuple[UnseenInstance, ...] = ()
    # An acknowledged instance delete which no listing has yet confirmed.
    acknowledged: bool = False
    # Recorded instances which a rental attached this volume to.
    attached: tuple[str, ...] = ()
    # A target which a delete goes to although no listing shows it.
    sends_first: bool = False
    sees_every_instance: bool = False

    def facts(self) -> tuple[str | None, Quote | None, Progress | None, object]:
        """Return what a preview showed, apart from where it was read."""
        seen = (self.unseen, self.acknowledged, self.attached, self.sends_first)
        return self.label, self.quote, self.progress, seen

    @property
    def absence_closes(self) -> bool:
        """Return whether a listing without the instance settles its acknowledgement.

        For one never shown the key must see every instance and its record fit.
        """
        sighted = self.sees_every_instance
        fits = all(sighted and not item.misfit for item in self.unseen)
        return self.acknowledged and fits

    @property
    def pending_deletion(self) -> bool:
        """Return whether a deletion is pending for the exact target."""
        return self.progress is not None

    @property
    def price_damaged(self) -> bool:
        """Return whether the recorded accepted hourly price cannot be read."""
        if self.quote is None or not isinstance(self.quote.terms, InstanceTerms):
            return False
        return self.quote.terms.hourly_rate is None

    @property
    def hourly_rate(self) -> Decimal | None:
        """Return the accepted hourly price; None if damaged or not recorded."""
        if self.quote is None or not isinstance(self.quote.terms, InstanceTerms):
            return None
        return self.quote.terms.hourly_rate
