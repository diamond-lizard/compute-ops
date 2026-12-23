#!/usr/bin/env python3
# Check restore-state --resume with make pytest.
"""Resume reassesses the installed snapshot and never installs again."""

from typing import TYPE_CHECKING

from cli_restore_support import Machine, plain_backup
from installation_support import install
from restore_install_support import gate, ident
from state_support import ACCOUNT

if TYPE_CHECKING:
    from pathlib import Path


def test_resume_without_a_recovery_is_refused(tmp_path: Path) -> None:
    machine = Machine(tmp_path, proof=ACCOUNT)
    install(machine.root)
    result = machine.run("--resume")
    assert (result.exit_code, machine.asked) == (1, 0), result.stdout + result.stderr
    assert "No incomplete restoration" in result.stderr


def test_resume_stays_pending_and_never_installs_again(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    first = machine.run("--from", str(plain_backup(tmp_path)))
    assert first.exit_code == 5, first.stdout + first.stderr
    installed = ident(machine.root)
    machine.key_missing = True
    unavailable = machine.run("--resume")
    assert unavailable.exit_code == 5, unavailable.stdout + unavailable.stderr
    assert "- provider_fault: vast" in unavailable.stdout
    machine.key_missing = False
    machine.proof = ACCOUNT
    proven = machine.run("--resume")
    assert proven.exit_code == 5, proven.stdout + proven.stderr
    assert "- provider_fault" not in proven.stdout
    assert "- incomplete_inventory: vast volume partial" in proven.stdout
    assert (machine.asked, ident(machine.root)) == (1, installed)
    assert len(gate(machine.root)) == 1
