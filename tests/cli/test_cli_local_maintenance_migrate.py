#!/usr/bin/env python3
# Run migrate-state against real disposable state with make pytest.
"""Absent, current and unsupported state is never upgraded or asked about."""

from typing import TYPE_CHECKING

import pytest
from cli_local_maintenance_support import Operator, unasked
from installation_support import install
from migration_source_support import upgrade
from older_state_support import mark_older

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.schema import SCHEMA_VERSION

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


@pytest.mark.parametrize("version", [3, 4, SCHEMA_VERSION - 1])
def test_older_state_is_refused_with_what_to_check_first(
    operator: Operator, version: int
) -> None:
    install(operator.state)
    mark_older(operator.state / "active" / DATABASE, version)
    refusal = (
        f"Error: No supported migration from state schema {version}; this release "
        "cannot upgrade it. Check on the provider's website that nothing recorded in "
        "this state still exists or bills, then use a new state directory, or keep "
        "using the release that wrote this one\n"
    )
    assert operator.migrate(Confirmation(ask=unasked)) == (1, "", refusal)
    assert not (operator.state / "backups").exists()
