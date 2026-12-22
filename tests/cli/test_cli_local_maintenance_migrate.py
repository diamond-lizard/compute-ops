#!/usr/bin/env python3
# Run migrate-state against real disposable state with make pytest.
"""Absent, current and unsupported state is never upgraded or asked about."""

from typing import TYPE_CHECKING

import pytest
from cli_local_maintenance_support import Operator, unasked
from installation_support import install
from migration_source_support import upgrade

from compute_ops.core.confirmation import Confirmation

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def operator(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Operator:
    return Operator(tmp_path, capsys)


def test_absent_and_current_state_are_reported_without_asking(
    operator: Operator,
) -> None:
    confirmation = Confirmation(ask=unasked)
    absent = f"No installation at {operator.state}; nothing to migrate.\n"
    assert operator.migrate(confirmation) == (0, absent, "")
    assert not operator.state.exists()
    install(operator.state)
    current = f"State at {operator.state} is already current; nothing was changed.\n"
    assert operator.migrate(confirmation) == (0, current, "")
    assert not (operator.state / "backups").exists()


def test_no_advance_consent_and_no_unsupported_upgrade(operator: Operator) -> None:
    install(operator.state)
    confirmation = Confirmation(ask=unasked)
    code, out, err = operator.migrate(confirmation, "--yes")
    assert (code, out) == (2, "")
    assert "--yes" in err
    upgrade(operator.state)
    code, out, err = operator.migrate(confirmation)
    assert (code, out) == (1, "")
    assert "No supported migration" in err
    assert not (operator.state / "backups").exists()
