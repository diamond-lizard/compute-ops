#!/usr/bin/env python3
# Check what a bootstrap holds during ssh, and read back what it recorded.
"""A hook runs inside every ssh call, where no grant may be held."""

from typing import TYPE_CHECKING

from state_fixtures import viewed

from compute_ops.core.state.completion import complete_rental
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.readiness import readiness

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from rental_fixtures import Execution

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.resources import Resource


def no_grant_held(owner: WriterLock) -> None:
    """Fail unless an exclusive installation grant can be taken right now."""
    with installation(owner.root, owner, exclusive=True):
        pass


def facts_of(root: Path, instance: Resource) -> Readiness:
    """Read the durable startup facts of a confirmed instance's rental."""
    assert instance.attempt_id is not None
    with viewed(root) as db:
        return readiness(db, instance.attempt_id)


def watching(owner: WriterLock, found: list[bool]) -> Callable[[], None]:
    """Return a hook that checks, inside each ssh call, what is and is not held.

    No installation grant may be held, and the first-use intent must be pending;
    each call appends whether the intent was found.
    """

    def during() -> None:
        no_grant_held(owner)
        with viewed(owner.root) as db:
            found.append(pending_pin(db, 1) is not None)

    return during


def completed(run: Execution, instance: Resource) -> None:
    """Finish the rental's bookkeeping and release its execution lock."""
    run.now += 1
    with run.step() as db:
        complete_rental(db, run.bound.account, instance.attempt_id or "", run.now)
    run.finish()
