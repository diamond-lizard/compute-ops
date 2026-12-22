#!/usr/bin/env python3
# Check restore-state --from with make pytest.
"""Consent, refusal and installation run over real disposable state."""

from typing import TYPE_CHECKING

import pytest
from cli_restore_support import Machine, plain_backup
from installation_support import install
from restore_install_script import OTHER
from restore_install_support import gate
from restore_preflight_support import fresh_unclear
from state_support import ACCOUNT

from compute_ops.cli.restore_anchor import mount_point
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def test_one_confirmation_declares_the_mount_point_and_installs(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path, proof=ACCOUNT)
    backup = plain_backup(tmp_path)
    ancestor = mount_point(machine.root, native_filesystem())
    result = machine.run("--from", str(backup))
    assert (result.exit_code, machine.asked) == (5, 1), result.stdout + result.stderr
    assert f"declares that {ancestor}, the mount point" in result.stderr
    assert "RECOVERY MODE IS ACTIVE (blocked)" in result.stdout
    assert "- incomplete_inventory: vast volume partial" in result.stdout
    assert len(gate(machine.root)) == 1


@pytest.mark.parametrize(
    ("reply", "terminal", "reason"),
    [("no", True, "declined"), ("yes", False, "not a terminal")],
)
def test_without_consent_no_state_is_created(
    tmp_path: Path, *, reply: str, terminal: bool, reason: str
) -> None:
    machine = Machine(tmp_path, proof=ACCOUNT, reply=reply, terminal=terminal)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, result.stdout) == (1, "")
    assert reason in result.stderr
    assert not machine.root.exists()


def test_same_account_install_does_not_need_a_credential(tmp_path: Path) -> None:
    machine = Machine(tmp_path, key_missing=True)
    install(machine.root)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert result.exit_code == 5, result.stdout + result.stderr
    assert "RECOVERY MODE IS ACTIVE" in result.stdout
    assert "restore-state --resume --config-file" in result.stdout
    assert "could not read the configured credential" in result.stderr
    assert len(gate(machine.root)) == 1


def test_another_account_without_proof_is_refused_unasked(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    before = install(machine.root, OTHER)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.asked) == (1, 0)
    assert "Cannot verify the incoming vast account" in result.stderr
    assert local_evidence(machine.root).observed == before


def test_lost_unresolved_create_is_refused_with_its_settlement(
    tmp_path: Path,
) -> None:
    with fresh_unclear(tmp_path) as (execution, _):
        sent = execution.attempt
    machine = Machine(tmp_path, proof=ACCOUNT)
    before = local_evidence(machine.root).observed
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.asked) == (1, 0)
    assert sent.label in result.stderr
    assert f"forget --attempt {sent.attempt_id}" in result.stderr
    assert local_evidence(machine.root).observed == before
