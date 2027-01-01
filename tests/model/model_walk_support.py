#!/usr/bin/env python3
# Drive the machine by hand, checking the invariants after every step.
"""Fixed sequences show that each rule can be reached."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from model_machine import placed

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from model_machine import Lifecycle


@contextmanager
def held(parent: Path) -> Iterator[Lifecycle]:
    """Hold one machine and remove its example afterwards."""
    machine = placed(parent)()
    try:
        yield machine
    finally:
        machine.teardown()


@contextmanager
def walking(parent: Path) -> Iterator[Lifecycle]:
    """Hold one machine and require the invariants at the end."""
    with held(parent) as machine:
        yield machine
        machine.safe()


def rented(machine: Lifecycle, policy: str, *replies: str, fault: str = "") -> None:
    """Rent; one reply is for the instance, two for a fresh volume and it."""
    volume, instance = replies if len(replies) > 1 else ("ok", replies[0])
    machine.rent(
        policy=policy, volume=volume, instance=instance, clean=False, fault=fault
    )
    machine.safe()


def cleaned(machine: Lifecycle, policy: str, *replies: str, fault: str = "") -> None:
    """Rent and clean the failed rental up within the same run."""
    volume, instance = replies if len(replies) > 1 else ("ok", replies[0])
    machine.rent(
        policy=policy, volume=volume, instance=instance, clean=True, fault=fault
    )
    machine.safe()
