#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_local.py
"""Restoration and migration work at the directory a link really leads to."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cli_local_maintenance_support import Operator
from cli_restore_support import Machine, plain_backup
from installation_support import install
from link_support import linked, retargeting, two_places
from restore_install_support import gate
from state_support import ACCOUNT

from compute_ops.core.confirmation import Confirmation
from compute_ops.maintenance import MigrationResult

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


@dataclass
class _Restoring(Machine):
    moving: bool = False

    def read_key(self, entry: str) -> str:
        """Change the link, once told to, as the credential is read."""
        if self.moving:
            retargeting(self.root, self.folder / "second")()
        return super().read_key(entry)


def test_a_resume_keeps_its_state(tmp_path: Path) -> None:
    first, second, _ = two_places(tmp_path)
    machine = _Restoring(tmp_path, proof=ACCOUNT)
    backup = plain_backup(tmp_path)
    assert machine.run("--from", str(backup)).exit_code == 5
    machine.moving = True
    resumed = machine.run("--resume")
    assert resumed.exit_code == 5, resumed.stderr
    assert len(gate(first)) == 1
    assert list(second.iterdir()) == []


def test_a_backup_through_a_link_is_kept_in_the_real_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    operator = Operator(tmp_path, capsys)
    real = tmp_path / "real"
    install(real)
    linked(operator.state, real)
    code, out, err = operator.backup()
    assert code == 0, err
    assert f"Backup created: {real}/backups/" in out


def test_migrate_is_given_the_real_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    operator = Operator(tmp_path, capsys)
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    linked(operator.state, real)
    given: list[Path] = []

    def workflow(root: Path, *_: object) -> MigrationResult:
        given.append(root)
        return MigrationResult("absent")

    code, out, err = operator.migrate(Confirmation(), workflow=workflow)
    assert (code, given) == (0, [real]), err
    assert f"No installation at {real};" in out
