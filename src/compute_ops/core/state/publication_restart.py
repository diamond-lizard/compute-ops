#!/usr/bin/env python3
# Reconcile a durable switch receipt without replaying a namespace operation.
"""Only a matching incoming seal permits the disappearance of old evidence."""

import os
from contextlib import ExitStack
from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.layout import Layout, inspect_layout
from compute_ops.core.state.layout_entries import RECEIPT, STAGE
from compute_ops.core.state.publication_check import check_visible, verify_incoming
from compute_ops.core.state.publication_disposal import check_disposal, discard
from compute_ops.core.state.publication_receipt import Phase, Stable, Switch
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.transactions import Stamp


class DisposalPendingError(StateError):
    """The new installation is authoritative but disposal remains unfinished."""


def _abandon(job: Publication, plan: Switch) -> None:
    with ExitStack() as stack:
        stage = pin(stack, job, STAGE + plan.token)
        verify_incoming(stage, plan)
    discard(job, plan, plan.incoming)
    if plan.prior is None:
        job.require_receipt(plan)
        os.unlink(RECEIPT, dir_fd=job.root)
        job.fs.sync_directory(job.root)
    else:
        job.persist(plan, Stable(plan.prior))


def _mapping(layout: Layout, plan: Switch) -> bool:
    if layout.active != plan.incoming:
        return False
    if plan.outgoing is None:
        return layout.stage is None
    if layout.stage is None:
        return plan.phase is Phase.SWITCHED
    return layout.stage == plan.token


def reconcile(job: Publication, plan: Switch) -> Stamp | None:
    """Reopen the observed mapping and finish or abandon; never rename it again."""
    job.require_receipt(plan)
    layout = inspect_layout(job.guard)
    if (
        plan.phase is Phase.PREPARED
        and layout.active == plan.outgoing
        and layout.stage == plan.token
    ):
        _abandon(job, plan)
        return None
    if not _mapping(layout, plan):
        message = "Contradictory publication mapping; preserve both installations"
        raise StateError(message)
    job.fs.sync_directory(job.root)
    installed = check_visible(job, plan)
    if layout.stage is not None and plan.outgoing is not None:
        _predecessor(job, plan, plan.outgoing)
    if plan.phase is Phase.PREPARED:
        switched = replace(plan, phase=Phase.SWITCHED)
        job.persist(plan, switched)
        plan = switched
    if layout.stage is not None and plan.outgoing is not None:
        _dispose(job, plan, plan.outgoing)
    job.persist(plan, Stable(plan.incoming))
    return installed


def _predecessor(job: Publication, plan: Switch, expected: str) -> None:
    with ExitStack() as stack:
        prior = pin(stack, job, STAGE + plan.token)
        prior.require_marker(expected)
        # Only a prepared receipt needs overlap proof before advancement.
        # Once switched, discard inventories every entry before its first unlink.
        if plan.phase is Phase.PREPARED and job.protected.identities:
            check_disposal(prior)


def _dispose(job: Publication, plan: Switch, old: str) -> None:
    try:
        discard(job, plan, old)
    except (StateError, OSError) as error:
        path = job.guard.root / (STAGE + plan.token)
        message = f"Installation switched; old-tree disposal pending at {path}: {error}"
        raise DisposalPendingError(message) from error
