#!/usr/bin/env python3
# Count over all examples what the random sequences actually reached.
"""A count of zero is reported, not failed: every run differs."""

import sys
from collections import Counter
from dataclasses import dataclass, field

# The situations in which each invariant can be broken at all.
PRECONDITIONS = (
    "I1 rent while a create is uncertain",
    "I1 replay while a create is uncertain",
    "I1 restore of a backup lacking an uncertain create",
    "I2 cleanup beside a pre-existing volume",
    "I2 cleanup of a rental using a pre-existing volume",
    "I3 a further delete on a partly used budget",
    "I4 resume with a retired consent on a live resource",
    "I4 cleanup with a retired consent on a live resource",
    "I4 advance destroy during recovery",
)


@dataclass(slots=True)
class Tally:
    """How often, and in how many examples, each thing was reached."""

    examples: int = 0
    times: Counter[str] = field(default_factory=Counter)
    reached: Counter[str] = field(default_factory=Counter)

    def add(self, seen: Counter[str]) -> None:
        """Take one finished example."""
        self.examples += 1
        self.times.update(seen)
        self.reached.update(seen.keys())

    def show(self) -> None:
        """Print the preconditions first, then everything else which was counted."""
        others = sorted(set(self.times) - set(PRECONDITIONS))
        sys.stdout.write(f"\nreached in {self.examples} examples:\n")
        for name in (*PRECONDITIONS, *others):
            where = f"{self.reached[name]} examples"
            sys.stdout.write(f"  {name}: {self.times[name]} times, {where}\n")
