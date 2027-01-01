#!/usr/bin/env python3
# Add deletion, backup and restoration to the other generated steps.
"""The complete machine, and a factory which places its examples."""

from typing import TYPE_CHECKING

from hypothesis import strategies as st
from hypothesis.stateful import precondition, rule
from model_delete import destroy_one, resume_deletes, targets
from model_outside_rules import OutsideRules
from model_restore import complete, restore, take_backup
from model_strategies import FAULTS, PICKS
from model_tally import Tally

if TYPE_CHECKING:
    from pathlib import Path


class Lifecycle(OutsideRules):
    """Every generated operation of the lifecycle."""

    @precondition(lambda self: bool(targets(self.site.world)))
    @rule(pick=PICKS, fault=FAULTS, advance=st.booleans())
    def destroy(self, *, pick: int, fault: str, advance: bool) -> None:
        """Destroy a known resource."""
        destroy_one(self.site, pick, fault, advance=advance)

    @rule(fault=FAULTS)
    def resume_deletes(self, *, fault: str) -> None:
        """Resume interrupted deletions."""
        resume_deletes(self.site, fault)

    @precondition(lambda self: len(self.site.backups) < 3)
    @rule()
    def backup(self) -> None:
        """Back the state up."""
        take_backup(self.site)

    @precondition(lambda self: self.site.backups)
    @rule(pick=PICKS)
    def restore(self, *, pick: int) -> None:
        """Restore an earlier backup."""
        restore(self.site, pick)

    @precondition(lambda self: self.site.ledger.recovering)
    @rule()
    def complete(self) -> None:
        """Complete the recovery."""
        complete(self.site)


def placed(parent: Path, counts: Tally | None = None) -> type[Lifecycle]:
    """Return the machine whose examples live below this directory."""

    class Placed(Lifecycle):
        base = parent
        tally = Tally() if counts is None else counts

    return Placed
