#!/usr/bin/env python3
# Arrange interrupted populated switches using real kernel calls with make pytest.
"""Keep exact old and new identities available to restart controls."""

from dataclasses import replace
from typing import TYPE_CHECKING

from publication_support import candidate

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication_receipt import Phase, Switch
from compute_ops.core.state.publication_stage import seal

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_context import Storage
    from compute_ops.core.state.transactions import Stamp


def pause_after_switch(
    root: Path,
    first: Stamp,
    media: Storage,
    *,
    phase: Phase = Phase.SWITCHED,
) -> Switch:
    """Leave a genuine exchanged pair with a durable pending receipt."""
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        job = media.checked(guard)
        stage, facts = candidate(job, first)
        plan = stage.plan(facts)
        seal(job, stage, plan)
        job.persist(stage.destination.previous, plan)
        job.fs.switch(guard, stage.name, "active", Move.EXCHANGE)
        if phase is Phase.PREPARED:
            return plan
        switched = replace(plan, phase=phase)
        job.persist(plan, switched)
        return switched
