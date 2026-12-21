#!/usr/bin/env python3
# Check readiness fails closed on changed trust, and recovers from durable facts.
"""A changed endpoint or pin, a late success and an interrupt leave honest state."""

from contextlib import nullcontext
from dataclasses import replace
from itertools import count
from typing import TYPE_CHECKING

import pytest
from bootstrap_watch import facts_of
from pin_support import slot_file, write_key
from readiness_fakes import OTHER, World, ports_for
from test_rental_readiness import rental

from compute_ops.core import readiness_terms as terms
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget


def ticks(trip: Callable[[], bool]) -> Iterator[int]:
    """Yield integer clock readings, interrupting the process once ``trip`` holds."""
    for tick in count(100):
        if trip():
            raise KeyboardInterrupt
        yield tick


@pytest.mark.parametrize(
    ("kind", "error"),
    [(kind, UnverifiedPinError) for kind in ("before", "instance", "after", "pin")]
    + [(kind, terms.AttachmentNotVerifiedError) for kind in ("late", "slow")],
)
def test_a_changed_endpoint_pin_or_late_success_never_commits(
    tmp_path: Path, kind: str, error: type[Exception]
) -> None:
    world, root = World(), tmp_path / "state"

    def tamper() -> None:
        if kind == "pin":
            write_key(slot_file(root), "SHA256:other")
        world.clock.now += 200.0 if kind == "late" else 0.0

    world.on_identity = tamper
    world.cost = 200.0 * (kind == "slow")
    with rental(tmp_path) as (run, instance, target):
        port, elsewhere = replace(target, port=101), replace(target, instance=OTHER)
        answers = {"before": port, "instance": elsewhere}

        def resolve() -> SshTarget:
            return answers.get(kind) or (
                port if kind == "after" and world.seen else target
            )

        with pytest.raises(error):
            ready_rental(run, instance, lambda _: target, ports_for(world, resolve))
        facts = facts_of(root, instance)
    assert (facts.mount_at, facts.completed_at) == (None, None)
    assert bool(world.timeouts) == (kind not in {"before", "instance"})


@pytest.mark.parametrize("recorded", [False, True])
def test_an_interrupt_is_recovered_from_durable_facts_without_new_probes(
    tmp_path: Path, *, recorded: bool
) -> None:
    world, root, verified = World(), tmp_path / "state", []
    world.on_identity = lambda: verified.append(True)
    with rental(tmp_path) as (run, instance, target):
        ports = ports_for(world, lambda: target)

        def done() -> bool:
            return facts_of(root, instance).mount_at is not None

        clock = ticks(done if recorded else lambda: bool(verified)).__next__
        with pytest.raises(KeyboardInterrupt):
            ready_rental(replace(run, clock=clock), instance, lambda _: target, ports)
        probes = (len(world.timeouts), len(world.fake.commands))
        guard: AbstractContextManager[object] = (
            nullcontext()
            if recorded
            else pytest.raises(StateError, match="recover_rental")
        )
        with guard:
            ready_rental(run, instance, lambda _: target, ports)
        facts = facts_of(root, instance)
    assert probes == (len(world.timeouts), len(world.fake.commands))
    assert (facts.mount_at is not None, facts.completed_at is not None) == (
        recorded,
        recorded,
    )
