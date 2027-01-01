#!/usr/bin/env python3
# Generate resources from outside, adoption and delayed visibility.
"""A volume from outside may be there before the first rental blocks the next."""

from hypothesis import strategies as st
from hypothesis.stateful import initialize, precondition, rule
from model_adopt import adopt_one, external
from model_rental_rules import RentalRules
from model_strategies import PICKS, STARTS

from compute_ops.providers.base.identity import ResourceKind


class OutsideRules(RentalRules):
    """Rules about what no rental here made or has seen yet."""

    @initialize(start=STARTS)
    def begin(self, *, start: str) -> None:
        """Start with or without a volume which no rental here made."""
        if start != "empty":
            external(self.site, ResourceKind.VOLUME)
        if start == "adopted":
            adopt_one(self.site, 0)

    @precondition(lambda self: self.site.world.hidden)
    @rule(pick=PICKS)
    def reveal(self, *, pick: int) -> None:
        """Let a delayed resource appear in the listings."""
        del self.site.world.hidden[pick % len(self.site.world.hidden)]
        self.site.note("revealed")

    @precondition(lambda self: len(self.site.ledger.preexisting) < 4)
    @rule(kind=st.sampled_from(["instance", "volume"]))
    def outside(self, *, kind: str) -> None:
        """Let a resource appear which no rental here made."""
        external(self.site, ResourceKind(kind))

    @precondition(lambda self: self.site.world.visible())
    @rule(pick=PICKS)
    def adopt(self, *, pick: int) -> None:
        """Adopt a shown resource."""
        adopt_one(self.site, pick)
