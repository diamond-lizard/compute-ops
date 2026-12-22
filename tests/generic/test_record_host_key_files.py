#!/usr/bin/env python3
# Check a lost sync leaves an intent, never trust, until resolution settles it.
"""The writer's real sync dependency is failed; the files and state are real."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_scene import line
from host_key_state import trusts
from host_sync_support import HostSync
from record_host_key_fixtures import bare
from state_fixtures import viewed

from compute_ops.core.host_key_recording import resolve_host_key_recording
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_first import record_first
from compute_ops.core.state.pin_first_preview import FirstPlan, preview_first
from compute_ops.core.state.pin_first_write import Wanted
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_recording import vast_recording

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene

KEY = "SHA256:first"


def publish(this: Scene, sync: HostSync) -> None:
    """Record the key through the state layer with ``sync`` as the writer's sync."""
    access = this.access
    wanted = Wanted(this.held.identity, "proxy:100", KEY)
    preview = preview_first(this.root, this.account, wanted, access.reader)
    plan = FirstPlan(preview, KEY, line("first"))
    with writer(this.root, sync_directory=sync) as owner:
        record_first(owner, this.account, plan, access.reader, access.clock)


@pytest.mark.parametrize("last", [False, True])
def test_a_lost_sync_leaves_an_intent_and_resolution_decides(
    tmp_path: Path, *, last: bool
) -> None:
    (tmp_path / "count").mkdir()
    (tmp_path / "lost").mkdir()
    counted = bare(tmp_path / "count")
    probe = HostSync(counted.root)
    publish(counted, probe)
    this = bare(tmp_path / "lost")
    with pytest.raises(StateError):
        publish(this, HostSync(this.root, len(probe.events) if last else 1))
    slot = this.target.slot
    with viewed(this.root) as db:
        assert pending_pin(db, slot) is not None
        assert host_key(db, slot) is None
    assert not trusts(this, KEY)
    recording = vast_recording(this.access, Operator().confirmation())
    done = resolve_host_key_recording(recording, this.held.identity)
    with viewed(this.root) as db:
        assert pending_pin(db, slot) is None
    assert done.fingerprint == (KEY if last else None)
    assert trusts(this, KEY) is last
