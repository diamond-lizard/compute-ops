#!/usr/bin/env python3
# Check captured pin provenance and the manifest size bound with make pytest.
"""Provenance is what SQL claims at capture; comparison never repairs it."""

from typing import TYPE_CHECKING

import pytest
from backup_pins_assess_support import ONE
from backup_pins_support import guarded, settled

from compute_ops.core.state.backup_manifest_types import MAX_ENTRIES
from compute_ops.core.state.backup_pins_compare import compare
from compute_ops.core.state.backup_pins_provenance import Provenance, capture_provenance
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

ENDPOINT = "example.invalid:22"
FIRST = "SHA256:first"


def test_a_settled_bootstrap_records_key_and_startup_evidence(tmp_path: Path) -> None:
    root = tmp_path / "state"
    settled(root)
    with guarded(root) as (_, db):
        found = capture_provenance(db)
    assert found == (
        Provenance(
            slot=ONE,
            pending=False,
            endpoint=ENDPOINT,
            fingerprint=FIRST,
            source="bootstrap",
            bootstrap_endpoint=ENDPOINT,
            bootstrap_fingerprint=FIRST,
        ),
    )


def test_a_pending_write_has_no_key_yet(tmp_path: Path) -> None:
    root = tmp_path / "state"
    settled(root, "ssh")
    with guarded(root) as (_, db):
        found = capture_provenance(db)
    (only,) = found
    assert (only.slot, only.pending, only.fingerprint) == (ONE, True, None)
    assert (only.bootstrap_endpoint, only.bootstrap_fingerprint) == (ENDPOINT, None)


def test_more_findings_than_a_manifest_holds_are_refused() -> None:
    many = tuple(
        Provenance(
            slot=slot_name(slot),
            pending=True,
            endpoint=None,
            fingerprint=None,
            source=None,
            bootstrap_endpoint=None,
            bootstrap_fingerprint=None,
        )
        for slot in range(1, MAX_ENTRIES + 2)
    )
    with pytest.raises(StateError, match="Too many"):
        compare(many, (), {})
