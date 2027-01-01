#!/usr/bin/env python3
# Reacquire an unfinished rental after a restart, to clean up or to replay it.
"""No grant survives a restart, so a replayed create must be refused."""

from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING

from create_attempt_support import Lookup, waiting
from model_cleanup import latest, sweep
from model_refusals import REFUSALS, refused
from rental_model_support import Killed
from state_support import ACCOUNT

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.operations import resume
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Iterator

    from model_site import Site

    from compute_ops.core.state.attempts import Attempt


def _release(run: RentalRun) -> None:
    if run.owner.activity.current == run.attempt.op_id:
        run.finish()


@contextmanager
def _resumed(site: Site, attempt: Attempt) -> Iterator[RentalRun]:
    with writer(site.bound.root) as owner:
        stamp = local_evidence(owner.root).observed
        decision = Decision(stamp, ACCOUNT, site.access.clock())
        resume(owner, decision, attempt.op_id)
        run = RentalRun(owner, ACCOUNT, site.access.clock, attempt)
        try:
            yield run
        finally:
            _release(run)


def clean_up(site: Site, fault: str) -> None:
    """Run the failed-rental cleanup of the latest instance rental again."""
    attempt = latest(site, "instance")
    if attempt is None:
        return
    site.world.fault = fault
    if site.retired_live():
        site.note("I4 cleanup with a retired consent on a live resource")
    try:
        with suppress(Killed), _resumed(site, attempt) as run:
            sweep(site, run, None)
    except REFUSALS as error:
        refused(site, "cleanup", error)


def replay(site: Site) -> None:
    """Try to send the latest create again from its reconstructed run."""
    attempt = latest(site, None)
    if attempt is None:
        return
    if site.ledger.uncertain:
        site.note("I1 replay while a create is uncertain")
    send = site.world.sender("ok")
    lookup = Lookup([site.world.look])
    try:
        with suppress(Killed), _resumed(site, attempt) as run:
            create_attempt(run, send, lookup, waiting()[0])
    except REFUSALS as error:
        refused(site, "replay", error)
