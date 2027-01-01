#!/usr/bin/env python3
# Check an unread outgoing state stays disclosed on resume and in reports.
"""Real restorations over a lost database; providers and the person are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_restore_support import Machine, plain_backup
from installation_support import install
from recovery_report_support import listing
from report_recovery_support import build, document, markdown
from restore_install_scenes import gapped, plain
from restore_install_script import Script
from restore_install_support import run
from restore_stage_fixtures import consistent
from state_support import ACCOUNT

from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from pathlib import Path


def test_resume_says_the_outgoing_state_was_not_read(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    install(machine.root)
    database = machine.root / "active" / DATABASE
    database.unlink()
    noted = f"Outgoing state was not fully read: database:missing:{database}:-"
    first = machine.run("--from", str(plain_backup(tmp_path)))
    assert (first.exit_code, machine.asked) == (5, 2), first.stdout + first.stderr
    machine.key_missing = True
    waiting = machine.run("--resume")
    assert waiting.exit_code == 5, waiting.stdout + waiting.stderr
    assert noted in waiting.stdout
    machine.key_missing = False
    machine.proof = ACCOUNT
    done = machine.run("--resume")
    assert done.exit_code == 0, done.stdout + done.stderr
    assert "Recovery is complete." in done.stdout
    assert noted in done.stdout


@pytest.mark.parametrize("lost", [False, True])
def test_reports_say_whether_the_outgoing_state_was_inspected(
    tmp_path: Path, *, lost: bool
) -> None:
    fx = consistent(tmp_path)
    (gapped if lost else plain)(tmp_path)
    root = tmp_path / "state"
    assert isinstance(run(tmp_path, fx, Script(root)), Installed)
    report = build(root, listing(ACCOUNT))
    assert document(report)["recovery"]["inspection_incomplete"] is lost
    said = "Outgoing state could not be fully inspected." in markdown(report)
    assert said is lost
