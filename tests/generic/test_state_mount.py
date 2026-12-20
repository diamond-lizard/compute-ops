#!/usr/bin/env python3
# Verify durable mount identity and level requirements with make pytest.
"""Neither SSH success alone nor a weaker observation satisfies the rental."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, MOUNT, POLICY
from startup_support import INSTANCE_ID, VOLUME_ID, startup
from state_support import ACCOUNT, observed

from compute_ops.core.state.completion import (
    MountEvidence,
    complete_rental,
    record_mount,
)
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_fresh_volume_needs_exact_bound_evidence(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    exact = MountEvidence(INSTANCE_ID, VOLUME_ID, MOUNT.path, MountLevel.EXACT)
    with pytest.raises(StateError, match="mount stage"), run.write() as db:
        record_mount(db, ACCOUNT, run.attempt_id, exact, 5)
    run.ssh()
    run.pin()
    with pytest.raises(StateError, match="Incomplete"), run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 8)
    before = observed(run.path)
    for wrong in (
        replace(exact, volume=ResourceId("another", VOLUME_ID.native_id)),
        replace(exact, volume=ResourceId(ACCOUNT.provider, "11")),
        replace(exact, instance=VOLUME_ID),
        replace(exact, path=MOUNT.path.rstrip("/")),
        replace(exact, level=MountLevel.ATTACHMENT),
    ):
        with pytest.raises(StateError, match="attachment"), run.write() as db:
            record_mount(db, ACCOUNT, run.attempt_id, wrong, 9)
    assert observed(run.path) == before
    with run.write() as db:
        record_mount(db, ACCOUNT, run.attempt_id, exact, 10)
    with snapshot(run.path) as db:
        facts = readiness(db, run.attempt_id)
        assert facts.ready
        assert facts.completed_at is None
        assert facts.instance == INSTANCE_ID
        assert facts.volume == VOLUME_ID
        assert facts.mount_path == MOUNT.path
        assert facts.achieved is MountLevel.EXACT
    with run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 11)
    with snapshot(run.path) as db:
        assert readiness(db, run.attempt_id).completed_at == 11
        status = db.execute("SELECT volume_cleanup FROM rental").fetchone()
        assert status == ("settled",)


@pytest.mark.parametrize("level", list(MountLevel))
def test_either_level_meets_minimum(tmp_path: Path, level: MountLevel) -> None:
    attachment = replace(MOUNT, existing=VOLUME_ID, level=MountLevel.ATTACHMENT)
    run = startup(tmp_path, replace(POLICY, attachment=attachment))
    run.ssh()
    run.pin()
    evidence = MountEvidence(INSTANCE_ID, VOLUME_ID, MOUNT.path, level)
    with run.write() as db:
        record_mount(db, ACCOUNT, run.attempt_id, evidence, 8)
    with snapshot(run.path) as db:
        facts = readiness(db, run.attempt_id)
        assert facts.ready
        assert facts.required is MountLevel.ATTACHMENT
        assert facts.achieved is level


def test_unattached_rental_refuses_mount_evidence(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    run.pin()
    evidence = MountEvidence(INSTANCE_ID, VOLUME_ID, MOUNT.path, MountLevel.EXACT)
    with pytest.raises(StateError, match="attachment"), run.write() as db:
        record_mount(db, ACCOUNT, run.attempt_id, evidence, 8)
