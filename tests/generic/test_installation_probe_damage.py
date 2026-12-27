#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_installation_probe_damage.py
"""Damage which only the recovery query reads is still reported as state."""

from typing import TYPE_CHECKING

import pytest
from damaged_page_support import tear_table
from state_fixtures import bind

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.recovery_snapshot import Evidence, publication_evidence
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_damaged_recovery_table_is_a_state_error(tmp_path: Path) -> None:
    root = bind(tmp_path).root
    # The pending recovery view reads this table; the catalog and binding do not.
    tear_table(root / "active" / DATABASE, "restoration")
    with pytest.raises(StateError, match="Cannot inspect state"):
        inspect_installation(root)
    assert publication_evidence(root) == Evidence()
