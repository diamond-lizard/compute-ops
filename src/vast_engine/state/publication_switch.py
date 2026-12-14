#!/usr/bin/env python3
# Commit a checked namespace change and resolve it by its durable receipt.
"""Never retry an ambiguous exchange or roll back a verified installation."""

from contextlib import ExitStack

from vast_engine.state.layout import inspect_layout
from vast_engine.state.native_rename import Move
from vast_engine.state.publication_io import Publication
from vast_engine.state.publication_receipt import Switch
from vast_engine.state.publication_restart import DisposalPendingError, reconcile
from vast_engine.state.publication_seal import Evidence
from vast_engine.state.publication_stage import Stage, seal
from vast_engine.state.publication_tree import pin
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp


class UncertainPublicationError(StateError):
    """The caller must inspect the durable mapping before any further action."""


def _ready(job: Publication, stage: Stage, plan: Switch) -> None:
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        tree.require_marker(plan.incoming)
        if stage.destination.inode is not None:
            pin(stack, job, "active").require_inode(stage.destination.inode)
    layout = inspect_layout(job.guard)
    mapping = layout.receipt, layout.active, layout.stage
    if mapping != (plan, plan.outgoing, plan.token):
        message = "Prepared installation mapping changed before publication"
        raise StateError(message)


def commit_stage(job: Publication, stage: Stage, expected: Evidence) -> Stamp:
    """Seal, recheck and publish only the sibling reserved during this attempt."""
    plan = stage.plan(expected)
    seal(job, stage, plan)
    stage.destination.verify(job, stage.token)
    mode = Move.EXCLUSIVE if plan.outgoing is None else Move.EXCHANGE
    try:
        job.persist(stage.destination.previous, plan)
        _ready(job, stage, plan)
        job.fs.switch(job.guard, stage.name, "active", mode)
        _swapped(job, stage)
    except (StateError, OSError) as error:
        message = f"Publication uncertain at {job.guard.root}; inspect before retry"
        raise UncertainPublicationError(message) from error
    try:
        installed = reconcile(job, plan)
    except DisposalPendingError:
        raise
    except (StateError, OSError) as error:
        message = f"Cannot confirm switched installation at {job.guard.root}; inspect"
        raise UncertainPublicationError(message) from error
    if installed is None:
        message = "Switch did not publish the prepared installation"
        raise UncertainPublicationError(message)
    return installed


def _swapped(job: Publication, stage: Stage) -> None:
    with ExitStack() as stack:
        pin(stack, job, "active").require_inode(stage.inode)
        if stage.destination.inode is not None:
            pin(stack, job, stage.name).require_inode(stage.destination.inode)
