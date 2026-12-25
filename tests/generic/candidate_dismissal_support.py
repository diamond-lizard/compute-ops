#!/usr/bin/env python3
# Script one dismissal question and keep what the operator was shown.
"""State is real; the provider, the operator and the terminal are scripted."""

import io
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from candidate_release_support import NONE, with_candidate
from fake_terminal import FakeTerminal
from settle_attempt_support import FakeLookup, Operator, access_to, status
from settle_run_support import run

from compute_ops.core.confirmation import Confirmation
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from pathlib import Path

    from candidate_support import Held
    from state_fixtures import Bound

    from compute_ops.core.settlement_lookup import Observed
    from compute_ops.core.state.attempts import Attempt, AttemptStatus

FOREIGN = ExactMatch("foreign_label")


@dataclass(slots=True)
class Case:
    """One unclear attempt with candidate 77 and the question asked about it."""

    bound: Bound
    attempt: Attempt
    lookup: FakeLookup = field(default_factory=lambda: FakeLookup([NONE]))
    operator: Operator = field(default_factory=Operator)
    out: io.StringIO = field(default_factory=io.StringIO)

    def script(self, held: list[Held], answers: list[Observed] | None = None) -> None:
        """Set what each ID read and each listing will say."""
        self.lookup = FakeLookup(answers or [NONE], held=held)

    def forget(self) -> None:
        """Run the settlement at a pretend terminal."""
        access, _ = access_to(self.bound)
        ask = Confirmation(
            ask=self.operator, output=self.out, input_stream=FakeTerminal()
        )
        run(access, self.lookup, self.attempt.attempt_id, ask)

    def status(self) -> AttemptStatus:
        """Read the attempt's status now."""
        return status(self.bound.root, self.attempt.attempt_id)


def case(parent: Path) -> Case:
    """Publish a fresh root holding the attempt with its candidate."""
    return Case(*with_candidate(parent))
