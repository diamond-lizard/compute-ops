#!/usr/bin/env python3
# Enumerate the cleanup matrix by trace name and build each failed rental.
"""Case data, plus the scene each case builds through the real services."""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from itertools import product
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, MOUNT, POLICY
from create_attempt_support import LOST, Lookup, Sender, waiting
from creation_support import started
from name_support import checked
from resource_fixtures import adopted

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Inconclusive,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from state_fixtures import Bound

    from compute_ops.core.rental_run import RentalRun

VOLUME = ResourceId("vast", "11")
POLICIES = {
    "fresh": FRESH,
    "none": POLICY,
    "existing": replace(POLICY, attachment=replace(MOUNT, existing=VOLUME)),
}

KILLS: tuple[tuple[str, ...], ...] = ((), ("after",), ("before", "before"))
OWN = [("neg", busy, kills) for busy in (False, True) for kills in KILLS]
VARIANTS: dict[str, list[tuple[str, bool, tuple[str, ...]]]] = {
    "fresh": [*OWN, ("unread", False, ())],
    "existing": [("neg", False, kills) for kills in KILLS[:2]],
    "none": [("neg", False, ())],
}


@dataclass(frozen=True, slots=True)
class Case:
    """Policy, hidden instance, label visibility, original wait, occupant, kills."""

    policy: str
    inst: str | None
    show: str
    wait: str
    occupied: bool
    kills: tuple[str, ...]

    @property
    def name(self) -> str:
        """Name every coordinate, so a failure identifies its exact trace."""
        busy = "occupied" if self.occupied else "free"
        kill = "+".join(self.kills) or "no-kill"
        inst = self.inst or "no-instance"
        return f"{self.policy}-{inst}-{self.show}-{self.wait}-{busy}-{kill}"


def cases() -> list[Case]:
    """Enumerate every bounded case: three policies, hidden or colliding IDs."""
    found: list[Case] = []
    for policy, variants in VARIANTS.items():
        insts = (None, "4242", "11")[: 2 if policy == "none" else 3]
        for inst, (wait, busy, kills) in product(insts, variants):
            shows = ("now", "after", "never") if inst else ("never",)
            found += [Case(policy, inst, s, wait, busy, kills) for s in shows]
    return found


@contextmanager
def scene(bound: Bound, case: Case) -> Iterator[tuple[RentalRun, Unresolved]]:
    """Fail an instance create through the real service, then hold the rental.

    The original wait's own answer comes back from the service; a manual
    volume exists beforehand for the pre-existing attachment.
    """
    if case.policy == "existing":
        adopted(bound, VOLUME.native_id, ResourceKind.VOLUME)
    with started(bound, POLICIES[case.policy]) as run:
        if case.policy == "fresh":
            create_attempt(run, Sender([VOLUME]), Lookup([]), waiting()[0])
            run.dispatch(INSTANCE, checked())
        unread = Inconclusive.LABELS_UNAVAILABLE
        read = unread if case.wait == "unread" else CompleteNegative()
        wait = create_attempt(run, Sender([LOST]), Lookup([read]), waiting()[0])
        assert isinstance(wait, Unresolved)
        yield run, wait
