#!/usr/bin/env python3
# Imported wherever a later failure would lose what earlier work did or left.
"""A note travels with the error, whose type, text and traceback stay as they are."""

import sqlite3
from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume_results import what
from compute_ops.core.rent_prior_report import prior_lines
from compute_ops.core.rent_report import Prior
from compute_ops.core.rent_standing import held_back
from compute_ops.core.rental_recovery_report import Handled, Recovery
from compute_ops.core.rental_resource_report import resources
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence
    from pathlib import Path

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.destroy_resume_results import Result
    from compute_ops.core.tool_identity import ToolIdentity


def keep(error: BaseException, lines: Iterable[str]) -> None:
    """Attach the report to the error or interrupt, which the caller raises on."""
    if text := "\n".join(lines):
        error.add_note(text)


@contextmanager
def noting(lines: Callable[[], Iterable[str]]) -> Iterator[None]:
    """Attach what ``lines`` says at the time to what passes through."""
    try:
        yield
    except (Exception, KeyboardInterrupt) as error:
        keep(error, lines())
        raise


def _check(tool: ToolIdentity) -> str:
    return f"check `{tool.command_name} status` and the Vast console"


def done_before(prior: Prior) -> tuple[str, ...]:
    """Report the earlier work which was finished before the error, if any."""
    if not (lines := prior_lines(prior)):
        return ()
    return (f"Earlier work done before the run stopped; {_check(prior.tool)}:", *lines)


def deletion_stopped(
    tool: ToolIdentity, target: Target | None, done: Sequence[Result]
) -> tuple[str, ...]:
    """Name the earlier deletion which the error stopped, and those before it."""
    name = "an earlier deletion" if target is None else f"deletion of {what(target)}"
    head = f"Resumed {name} did not finish; its target may still exist and bill"
    said = f"{head}; {_check(tool)}."
    return (said, *done_before(Prior(tuple(done), Recovery(), tool)))


def _known(root: Path, tool: ToolIdentity, op_id: str) -> tuple[str, ...]:
    """Read what is recorded of one rental; a second failure must not hide the first."""
    try:
        with installation(root) as tree, snapshot(tree) as db:
            work = cleanup_state(db, op_id)
            standing = held_back(db, work, tool.command_name)
    except StateError, OSError, sqlite3.Error, ValueError, TypeError:
        return ("  Its record could not be read again.",)
    both = (("instance", work.instance), ("volume", work.volume))
    made = [
        f"  {kind} creation of attempt {one.attempt_id}, label {one.label}"
        for kind, one in both
        if one is not None
    ]
    if standing:
        return (*made, standing)
    held = Handled(op_id, resources=resources(work, tool.command_name))
    return (*made, *prior_lines(Prior((), Recovery((held,)), tool))[1:])


def rental_stopped(
    root: Path,
    tool: ToolIdentity,
    order: Sequence[tuple[str, str]],
    handled: Sequence[Handled],
) -> tuple[str, ...]:
    """Name where the recheck of ``order`` stopped, and what it had handled."""
    done = done_before(Prior((), Recovery(tuple(handled)), tool))
    if len(handled) == len(order):
        head = "The check of released labels did not finish; one may still bill"
        return (f"{head}; {_check(tool)}.", *done)
    op_id = order[len(handled)][0]
    head = f"The recheck of earlier rental {op_id} did not finish; it may bill"
    return (f"{head}; {_check(tool)}.", *_known(root, tool, op_id), *done)
