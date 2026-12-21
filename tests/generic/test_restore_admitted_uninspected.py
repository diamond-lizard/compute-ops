#!/usr/bin/env python3
# Stage and publish over an unreadable destination with make pytest.
"""The outgoing database is never opened; the receipt format is unchanged."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from restore_admitted_stage import blind, stage_admitted
from restore_admitted_support import corrupt_database, database
from restore_stage_fixtures import consistent
from restore_stage_site import destination, guarded
from restore_stage_support import Tampering, stage_dir

from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.publication_switch import commit_stage

if TYPE_CHECKING:
    from pathlib import Path


def test_unreadable_destination_is_replaced_with_the_stable_receipt(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    corrupt_database(root)
    with destination(tmp_path) as site:
        where, _ = blind(site)
        staged = stage_admitted(site, fx, where)
        assert database(root).read_bytes() == b"not a database"
        with guarded(site) as job:
            installed = commit_stage(job, staged.stage, staged.evidence)
    new = staged.evidence.stamp.installation_id
    assert installed == staged.evidence.stamp
    assert new != first.installation_id
    assert (root / "active" / MARKER).read_bytes().endswith(f"{new}\n".encode())
    assert (root / RECEIPT).read_bytes() == Stable(new).encode()
    assert stage_dir(root) == []


def test_doubtful_stage_is_kept_and_the_unreadable_original_untouched(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    corrupt_database(root)
    with destination(tmp_path) as site:
        where, seen = blind(site)
        doubtful = Tampering(where.previous, None, where.inode, uninspected=seen)
        with pytest.raises(RuntimeError) as caught:
            stage_admitted(site, fx, doubtful)
    (kept,) = stage_dir(root)
    assert any(str(kept) in note for note in caught.value.__notes__)
    assert database(root).read_bytes() == b"not a database"
    assert (root / RECEIPT).read_bytes() == Stable(first.installation_id).encode()
