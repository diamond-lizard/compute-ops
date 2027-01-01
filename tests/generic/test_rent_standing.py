#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_standing.py
"""An earlier rental which is ready, or may yet be, gets no delete command."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup
from rental_later_recovery_support import bootstrapped, interrupted, recover, rows
from restore_preflight_support import active_database

from compute_ops.core.rent_prior_report import prior_lines
from compute_ops.core.rent_report import Prior
from compute_ops.core.rent_standing import undecided
from compute_ops.core.stopped_work import rental_stopped
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

UNDECIDED = undecided("compute-ops")
KEPT = (
    "  instance vast:0009 is recorded as ready: this rental is kept, not cleaned "
    "up, and may be billing; no delete command is given"
)


def stopped(bound: Bound) -> tuple[str, ...]:
    """Word a recheck which stopped at the only rental before handling it."""
    ((op,),) = rows(bound, "SELECT op_id FROM operation")
    order = [(str(op), "vast")]
    return rental_stopped(bound.root, DEFAULT_TOOL_IDENTITY, order, [])


@pytest.mark.parametrize(
    ("settled", "line"), [(True, KEPT), (False, UNDECIDED)], ids=["ready", "pin"]
)
def test_a_stopped_recheck_does_not_advise_deleting(
    tmp_path: Path, *, settled: bool, line: str
) -> None:
    bound = bootstrapped(tmp_path, "SHA256:first\n", settled=settled)
    said = stopped(bound)
    assert said[-1] == line
    assert "destroy-" not in "\n".join(said)


def test_a_refused_pin_repair_gets_no_delete_command(tmp_path: Path) -> None:
    bound = bootstrapped(tmp_path, "SHA256:one SHA256:two\n")
    found, _ = recover(bound, Lookup([CompleteNegative()]))
    said = prior_lines(Prior((), found, DEFAULT_TOOL_IDENTITY))
    assert UNDECIDED in said
    assert any("instance vast:0009 is not confirmed gone" in line for line in said)
    assert "destroy-" not in "\n".join(said)


def test_a_damaged_value_does_not_replace_the_first_error(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "instance")
    database = active_database(bound.root)
    with closing(sqlite3.connect(database, autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute("UPDATE rental SET cleanup_wait_s = -1")
    assert "  Its record could not be read again." in stopped(bound)
