#!/usr/bin/env python3
# Name a created resource whose record could not be saved.
"""The ID and label are reported, and the ID is kept while state still allows."""

from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.attempts import mark_unclear, read_attempt
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unproven_ids import unproven_id
from compute_ops.core.state.volume_findings import store_named_id
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt


UNRECORDED = "the ID could not be confirmed as recorded, so keep this message"


class UnsavedCreateError(StateError):
    """Saving an ID that a create reply or a lookup gave did not complete."""


def _store(run: RentalRun, attempt_id: str, native_id: str, *, named: bool) -> None:
    at = run.clock()
    with run.step(at) as db:
        if named:
            mark_unclear(db, run.proof, attempt_id, at)
            store_named_id(db, attempt_id, native_id)
        else:
            mark_unclear(db, run.proof, attempt_id, at, native_id)


def _recorded(run: RentalRun, attempt_id: str, native_id: str) -> bool:
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        attempt = read_attempt(db, attempt_id)
    return native_id in (unproven_id(attempt), attempt.result_id)


def _keep(
    run: RentalRun, attempt_id: str, native_id: str, said: str, *, named: bool
) -> bool:
    """Try once to keep the ID, and say whether state now holds it."""
    try:
        with suppress(Exception):
            _store(run, attempt_id, native_id, named=named)
        with suppress(Exception):
            return _recorded(run, attempt_id, native_id)
    except BaseException as again:
        again.add_note(f"{said}; {UNRECORDED}")
        raise
    return False


@contextmanager
def saving(
    run: RentalRun,
    attempt: Attempt,
    native_id: str,
    subject: str = "created",
    *,
    named: bool = False,
) -> Iterator[None]:
    """Save the ID; any failure or interrupt names it, the kind and the label.

    ``subject`` says what the ID is, so that a candidate is never called created.
    An error becomes ``UnsavedCreateError`` with the original as its cause. An
    interrupt stays itself and carries the same words as notes. Either way the
    run keeps the ID of a created resource, never of a candidate. ``named`` keeps
    the ID as the one a create reply named, not as a candidate.
    """
    try:
        yield
    except BaseException as error:
        made = ResourceId(attempt.provider, native_id)
        if subject == "created":
            run.unsaved = (attempt.quote.kind, made)
        name = qualified(made)
        said = (
            f"Saving {subject} {attempt.quote.kind.value} {name} for the attempt "
            f"labelled {attempt.label} did not complete; it may exist and be billing"
        )
        error.add_note(said)
        if not _keep(run, attempt.attempt_id, native_id, said, named=named):
            error.add_note(UNRECORDED)
            said = f"{said}; {UNRECORDED}"
        if isinstance(error, Exception):
            message = f"{said}: {error}"
            raise UnsavedCreateError(message) from error
        raise
