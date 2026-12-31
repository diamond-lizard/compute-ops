#!/usr/bin/env python3
# Run bounded create outcomes through the real services, with make pytest.
"""A scripted provider answers; the grant, writer and state are all real."""

from contextlib import suppress
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE, POLICY, prepared
from create_attempt_support import LIMITED, LOST, Lookup, Sender, exact, failed, waiting
from creation_support import started
from name_support import checked
from rental_model_support import Killed, Out
from state_fixtures import viewed

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.state.attempts import read_attempt
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Inconclusive,
)

if TYPE_CHECKING:
    from create_attempt_support import Reply, Seen
    from rental_model_support import Pair, Script
    from state_fixtures import Bound

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt


def replies(out: Out, native: str) -> list[Reply]:
    """Script what the provider answers for each request an outcome sends."""
    found = ResourceId("vast", native)
    refusal = failed(FailureCause.OTHER, proven=True)
    table: dict[Out, list[Reply]] = {
        Out.OK: [found],
        Out.REFUSED: [refusal],
        Out.RATE_OK: [LIMITED, found],
        Out.RATE_EXHAUSTED: [LIMITED, LIMITED],
        Out.KILLED: [Killed()],
        Out.UNSENT: [],
    }
    return table.get(out, [LOST])


def seen(out: Out, native: str) -> Seen:
    """Script the label lookup that follows a lost reply."""
    if out is Out.LOST_MATCH:
        return exact(native)
    if out is Out.LOST_UNREAD:
        return Inconclusive.LABELS_UNAVAILABLE
    return CompleteNegative()


def serve(
    run: RentalRun, sender: Sender, out: Out, native: str, *, later: bool
) -> None:
    """Dispatch a later stage, send once through the real service, absorb a kill."""
    if later:
        run.dispatch(INSTANCE, checked())
    if out is Out.UNSENT:
        return
    look = Lookup([seen(out, native)])
    with suppress(Killed):
        create_attempt(
            run, sender, look, waiting()[0], lambda: prepared(run.attempt.quote)
        )


def rent(bound: Bound, *, fresh: bool, script: Script) -> Sender:
    """Run one rent under a new writer and return what reached the provider."""
    ids = ("11", "4242") if fresh else ("4242",)
    flat = [r for stage, out in enumerate(script) for r in replies(out, ids[stage])]
    sender = Sender(flat)
    with started(bound, FRESH if fresh else POLICY) as run:
        for stage, out in enumerate(script):
            serve(run, sender, out, ids[stage], later=bool(stage))
    return sender


def durable(bound: Bound) -> tuple[list[Pair], int, int]:
    """Read attempts in creation order, distinct labels and resources."""
    with viewed(bound.root) as db:
        rows = db.execute("SELECT kind, status FROM attempt ORDER BY rowid")
        pairs = [(kind, state) for kind, state in rows]
        labels = db.execute("SELECT count(DISTINCT label) FROM attempt").fetchone()
        made = db.execute("SELECT count(*) FROM resource").fetchone()
    return pairs, int(labels[0]), int(made[0])


def last_attempt(bound: Bound) -> Attempt:
    """Read the most recently created attempt from a fresh snapshot."""
    with viewed(bound.root) as db:
        sql = "SELECT attempt_id FROM attempt ORDER BY rowid DESC"
        return read_attempt(db, db.execute(sql).fetchone()[0])
