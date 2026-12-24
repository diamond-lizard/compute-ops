#!/usr/bin/env python3
# Check resuming a by-hand delete that never left, for a failed rental's instance.
"""A real delivery and destroy on real state; the provider port is scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_resume_support import KindPort
from forget_support import agreed
from port_script_support import Before
from port_support import at
from rent_delivery_support import Site, plan_of, ports_of
from shown_support import shown
from state_fixtures import viewed
from test_rent_delivery import go
from test_unseen_cleanup import MACHINE, Hidden, never_ready

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteBudget, Presence
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def nap(_: float) -> None:
    """Never really pause between tries."""


def next_cleanup(place: Site) -> ResourceKind | None:
    """Read what the failed rental has to clean up first."""
    with viewed(place.access.root) as db:
        op_id = db.execute("SELECT op_id FROM rental").fetchone()[0]
        return cleanup_state(db, op_id).first


def test_it_is_sent_before_the_instance_can_count_as_gone(tmp_path: Path) -> None:
    # The unreadable instance stops cleanup before it opens its own deletion.
    place = Site(parent=tmp_path, port=KindPort([Presence.UNKNOWN]))
    ports = replace(ports_of(place), target=never_ready(sighted=True))
    go(place, plan_of(place), ports)
    stranded = KindPort([Presence.LIVE], [Before(KeyboardInterrupt())])
    plan = Plan(agreed(), DeleteBudget(3, 0), nap)
    preview = shown(place, vast_id=4242)
    with pytest.raises(KeyboardInterrupt):
        destroy(stranded, place.access, at("4242"), preview, plan)
    assert next_cleanup(place) is ResourceKind.INSTANCE
    port = Hidden([Presence.ABSENT], [Sent(Reply.DELETED)])
    found = {"vast": Resolved(port, place.bound.account)}
    with writer(place.access.root) as owner:
        resume_interrupted(owner, place.access, found.get, nap)
    assert port.sends == [MACHINE]
    assert next_cleanup(place) is ResourceKind.VOLUME
