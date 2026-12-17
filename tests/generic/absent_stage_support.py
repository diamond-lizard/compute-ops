#!/usr/bin/env python3
# Prove pending first-use and known-loss restart behaviour with make pytest.
"""Only a proven first-use abandonment can return to a locks-only root."""

from typing import TYPE_CHECKING

from publication_support import storage
from state_support import ACCOUNT

from vast_engine.state.database import initialize, snapshot
from vast_engine.state.installation import guarded_installation, installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.publication import ensure_bound
from vast_engine.state.publication_context import Destination
from vast_engine.state.publication_copy import CopyInput, prepare_copy
from vast_engine.state.publication_receipt import Stable
from vast_engine.state.publication_seal import initial
from vast_engine.state.publication_stage import reserve, seal
from vast_engine.state.recovery import RestoreReceipt

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.publication_io import Publication
    from vast_engine.state.transactions import Stamp


def prepare_absent(job: Publication, source: Path, prior: Stamp | None) -> None:
    """Stop after the durable prepared receipt but before the namespace call."""
    previous = Stable(prior.installation_id) if prior is not None else None
    stage = reserve(job, Destination(previous, None, None))
    if prior is None:
        owner = job.guard.require_exclusive()
        with guarded_installation(job.guard, owner, stage=stage) as tree:
            first = initialize(tree.path, tree, ACCOUNT)
        expected = initial(first, ACCOUNT)
    else:
        with installation(source) as tree, snapshot(tree) as db:
            data = CopyInput(db, prior, ACCOUNT, RestoreReceipt("lost", 200), ())
            expected = prepare_copy(job, stage, data)
    plan = stage.plan(expected)
    seal(job, stage, plan)
    job.persist(previous, plan)


def prepare_root(root: Path, *, lost: bool) -> Stamp | None:
    """Model a prior stable witness and a separately preserved source snapshot."""
    media = storage(root.parent)
    prior = None
    if lost:
        with writer(root.parent / "source", create=True) as source:
            prior = ensure_bound(source, media, lambda: ACCOUNT)
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        job = media.checked(guard)
        if prior is not None:
            job.persist(None, Stable(prior.installation_id))
        prepare_absent(job, root.parent / "source", prior)
    return prior
