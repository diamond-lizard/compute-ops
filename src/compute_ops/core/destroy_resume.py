#!/usr/bin/env python3
# Resume the explicit deletions an ordinary interruption left behind, before a rental.
"""Borrow the caller's writer for the whole pass; no prompt, no new authority."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.destroy_resume_results import BILLING, Result, Status, what
from compute_ops.core.destroy_resume_target import resume_one
from compute_ops.core.listed_wait import Pace
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.resumable_deletes import candidate, resumable_ids
from compute_ops.core.stopped_work import deletion_stopped, noting

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.destroy_resume_results import Resolver
    from compute_ops.core.progress_preference import ProgressPreference
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess


def _candidate(root: Path, delete_id: str) -> Deletion | None:
    with installation(root) as tree, snapshot(tree) as db:
        return candidate(db, delete_id)


def attend(
    owner: WriterLock,
    access: StateAccess,
    resolve: Resolver,
    intent: Deletion,
    pace: Pace,
) -> Result:
    """Resolve the provider for one deletion and resume it, or say it is unavailable.

    A deleted instance has its pending pin disposal finished here, once its
    operation lock is released and while the writer is still held.
    """
    resolved = resolve(intent.identity.provider)
    if resolved is None:
        target = Target(intent.identity, intent.kind)
        text = f"no provider is available for {what(target)}"
        return Result(target, Status.UNRESOLVED, f"{text}; nothing changed; {BILLING}")
    result = resume_one(owner, access, resolved, intent, pace)
    if result.status is Status.DELETED:
        args = (intent.identity, intent.kind, access.clock())
        dispose_pin(owner, resolved.proof, *args)
    return result


def resume_interrupted(
    owner: WriterLock,
    access: StateAccess,
    resolve: Resolver,
    sleep: Callable[[float], None],
    progress: ProgressPreference | None = None,
) -> tuple[Result, ...]:
    """Finish what ordinary interruptions left, instances before volumes.

    The caller's live writer stays held throughout, so a later rental keeps its
    exclusivity; only each target's own operation lock is taken and released.
    The eligible IDs are listed once and each is re-read when its turn comes,
    skipping any an earlier target settled or retired. Every target is judged
    on its own: an unresolved provider, another account, unknown evidence or a
    refusal is reported and the pass goes on. Only the original budget is
    spent, nothing runs while a restoration recovery is pending, and storage
    failures and interrupts are never swallowed.
    """
    owner.require_root(access.root)
    owner.activity.require_idle()
    with installation(owner.root) as tree, snapshot(tree) as db:
        order = resumable_ids(db)
    results: list[Result] = []
    pace = Pace(sleep, progress)
    target: Target | None = None
    intents = (_candidate(owner.root, delete_id) for delete_id in order)
    with noting(lambda: deletion_stopped(access.tool, target, results)):
        for intent in filter(None, intents):  # each is read when its turn comes
            target = Target(intent.identity, intent.kind)
            results.append(attend(owner, access, resolve, intent, pace))
            target = None
    return tuple(results)
