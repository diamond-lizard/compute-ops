#!/usr/bin/env python3
# Verify non-creating application inspection and prior loss handling with make pytest.
"""No missing or interrupted installation may silently turn into an empty account."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from installation_support import install, restore_copy

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status, inspect_layout
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication_receipt import Phase, Stable, Switch
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def test_absence_does_not_prepare_any_files(tmp_path: Path) -> None:
    root = tmp_path / "new" / "state"
    assert inspect_installation(root).layout.status is Status.ABSENT
    assert not list(tmp_path.iterdir())
    with writer(root, create=True) as owner:
        assert inspect_installation(root).layout.status is Status.ABSENT
        assert {p.name for p in root.iterdir()} == {"writer.lock"}
        with installation_guard(root, exclusive=owner, prepare=True) as guard:
            assert inspect_layout(guard).status is Status.ABSENT
    before = set(root.iterdir())
    assert inspect_installation(root).observed is None
    assert set(root.iterdir()) == before
    assert root.parent.stat().st_mode & 0o077 == 0


def test_only_guarded_active_state_can_supply_binding_evidence(tmp_path: Path) -> None:
    first = install(tmp_path)
    with writer(tmp_path):
        inspection = inspect_installation(tmp_path)
        assert inspection.layout.status is Status.MANAGED
        assert inspection.observed == first
        assert inspection.recovery is None
    restore_copy(tmp_path, first)
    replacement = inspect_installation(tmp_path)
    assert replacement.recovery is not None
    assert replacement.observed is not None
    assert replacement.observed == replacement.recovery.current
    assert replacement.observed.installation_id != first.installation_id


def test_lost_active_is_not_first_use(tmp_path: Path) -> None:
    prior = install(tmp_path)
    (tmp_path / "active").rename(tmp_path / "preserved")
    found = inspect_installation(tmp_path)
    assert found.layout.status is Status.LOST
    assert found.layout.receipt == Stable(prior.installation_id)
    assert found.observed is None
    with pytest.raises(StateError, match="restore"):
        local_evidence(tmp_path)
    assert not (tmp_path / "active").exists()


@pytest.mark.parametrize("phase", list(Phase))
def test_interrupted_switch_never_replays(tmp_path: Path, phase: Phase) -> None:
    prior = install(tmp_path).installation_id
    new, token = uuid4().hex, uuid4().hex
    stage = tmp_path / f"stage-{token}"
    stage.mkdir(mode=0o700)
    pending = Switch(phase, prior, prior, new, token, "c" * 64)
    witness = tmp_path / RECEIPT
    witness.write_bytes(pending.encode())
    found = inspect_installation(tmp_path)
    assert found.layout.status is Status.INTERRUPTED
    assert found.layout.receipt == pending
    assert found.layout.active == prior
    assert found.layout.stage == token
    with pytest.raises(StateError, match="Interrupted"):
        local_evidence(tmp_path)
    assert witness.read_bytes() == pending.encode()
    assert stage.is_dir()


def test_staging_residue_is_not_an_active_database(tmp_path: Path) -> None:
    with (
        writer(tmp_path, create=True) as owner,
        installation_guard(tmp_path, exclusive=owner, prepare=True),
    ):
        stage = tmp_path / f"stage-{uuid4().hex}"
        stage.mkdir(mode=0o700)
    assert inspect_installation(tmp_path).layout.status is Status.INTERRUPTED
    (tmp_path / f"stage-{uuid4().hex}").mkdir(mode=0o700)
    with pytest.raises(StateError, match="Ambiguous"):
        inspect_installation(tmp_path)
    assert stage.is_dir()
