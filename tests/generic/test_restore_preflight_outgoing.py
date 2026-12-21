#!/usr/bin/env python3
# Distinguish absent, lost, missing, damaged and refused outgoing trees.
"""Namespace refusals stay errors; database faults are scoped gaps."""

from typing import TYPE_CHECKING

from installation_support import install
from restore_preflight_support import active_database, only_gap, seen

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_gaps import unseen
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing
from compute_ops.core.state.layout import Status
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path


def test_untouched_root_is_absent_and_stays_untouched(tmp_path: Path) -> None:
    root = tmp_path / "state"
    with writer(root, create=True) as owner:
        before = sorted(p.name for p in root.iterdir())
        outgoing = capture_outgoing(owner)
        assert sorted(p.name for p in root.iterdir()) == before
    assert outgoing.status is Status.ABSENT
    assert outgoing.exposure == unseen()


def test_managed_empty_tree_reads_clean(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    outgoing = seen(root)
    assert outgoing.status is Status.MANAGED
    assert outgoing.exposure.gaps == ()
    assert outgoing.exposure.creates == ()
    assert outgoing.exposure.stamp == first


def test_missing_database_in_a_managed_tree_is_a_gap(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    active_database(root).unlink()
    assert only_gap(root, Status.MANAGED) == (
        GapSection.DATABASE,
        GapReason.MISSING,
        active_database(root),
    )


def test_corrupt_database_is_a_distinct_gap(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    active_database(root).write_bytes(b"not a database" * 512)
    assert only_gap(root, Status.MANAGED) == (
        GapSection.DATABASE,
        GapReason.UNREADABLE,
        active_database(root),
    )
