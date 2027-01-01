#!/usr/bin/env python3
# Generate rentals, their cleanups and restarts.
"""The invariant runs after every step; state lives in a directory per example."""

import shutil
from typing import TYPE_CHECKING, ClassVar

from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule
from model_rent import rent
from model_restart import clean_up, replay
from model_site import check, new_site
from model_strategies import FAULTS, POLICIES, REPLIES

if TYPE_CHECKING:
    from pathlib import Path

    from model_tally import Tally


def _attempted(machine: RentalRules) -> bool:
    ledger = machine.site.ledger
    return bool(ledger.labels or ledger.uncertain)


class RentalRules(RuleBasedStateMachine):
    """Rules about creations and what follows from them."""

    base: ClassVar[Path]
    tally: ClassVar[Tally]

    def __init__(self) -> None:
        """Publish a new installation for this example."""
        super().__init__()
        self.site = new_site(self.base)

    def teardown(self) -> None:
        """Count what was reached and remove this example entirely."""
        self.tally.add(self.site.seen)
        shutil.rmtree(self.site.base)

    @invariant()
    def safe(self) -> None:
        """Check every invariant."""
        check(self.site)

    @rule(
        policy=POLICIES,
        volume=REPLIES,
        instance=REPLIES,
        clean=st.booleans(),
        fault=FAULTS,
    )
    def rent(
        self, *, policy: str, volume: str, instance: str, clean: bool, fault: str
    ) -> None:
        """Rent, with a reply per stage."""
        rent(self.site, policy, (volume, instance), clean=clean, fault=fault)

    @precondition(_attempted)
    @rule(fault=FAULTS)
    def clean(self, *, fault: str) -> None:
        """Restart and clean up a failed rental."""
        clean_up(self.site, fault)

    @precondition(_attempted)
    @rule()
    def replay(self) -> None:
        """Restart and try to send the latest create again."""
        replay(self.site)
