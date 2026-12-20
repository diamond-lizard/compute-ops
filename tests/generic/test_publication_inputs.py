#!/usr/bin/env python3
# Exercise protected source and destination overlap before publication.
"""An alias must not let a source be replaced, even with different spelling."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from protected_support import alternate
from publication_support import candidate, publish_copy, storage
from state_support import ACCOUNT

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.publication_switch import commit_stage
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import os
    from pathlib import Path


@pytest.mark.parametrize(
    "relative",
    [
        ".",
        "state",
        "state/active",
        "state/active/known-hosts",
        "state/active/known-hosts/0000000000000001",
        "state/active/operations",
        "state/active/state.sqlite3",
        "state/active/managed.v1",
        "state/publication.v1",
    ],
)
def test_external_alias_blocks_reservation(tmp_path: Path, relative: str) -> None:
    root = tmp_path / "state"
    first = install(root)
    original = (root / RECEIPT).read_bytes()
    media = alternate(tmp_path, tmp_path / relative)
    with pytest.raises(StateError, match="Protected input"):
        publish_copy(root, first, media)
    assert not list(root.glob("stage-*"))
    assert (root / RECEIPT).read_bytes() == original
    assert inspect_installation(root).observed == first


def test_missing_destination_still_checks_ancestry(tmp_path: Path) -> None:
    root = tmp_path / "state"
    media = alternate(tmp_path, tmp_path)
    with (
        pytest.raises(StateError, match="input"),
        writer(root, create=True, inputs=media) as owner,
    ):
        ensure_bound(owner, media, lambda: ACCOUNT)
    assert not root.exists()
    assert not list(root.glob("stage-*"))


def test_input_changed_between_reservation_and_commit(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    backup = tmp_path / "backup"
    backup.mkdir()
    media = replace(storage(tmp_path), protected=(backup,))
    original = (root / RECEIPT).read_bytes()
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        job = media.checked(guard)
        stage, evidence = candidate(job, first)
        backup.rename(tmp_path / "original")
        backup.mkdir()
        with pytest.raises(StateError, match="Protected input changed"):
            commit_stage(job, stage, evidence)
    assert (root / RECEIPT).read_bytes() == original
    assert (root / stage.name).is_dir()
    assert (tmp_path / "original").is_dir()


def test_case_variant_with_same_identity(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    active = root / "active"
    variant = tmp_path / "STATE" / "ACTIVE"
    variant.mkdir(parents=True, exist_ok=True)

    def inspect(path: Path) -> os.stat_result:
        return active.stat() if path == variant else path.stat()

    media = replace(storage(tmp_path), protected=(variant,), input_stat=inspect)
    with pytest.raises(StateError, match="Protected input"):
        publish_copy(root, first, media)
    assert inspect_installation(root).observed == first
    assert not list(root.glob("stage-*"))
