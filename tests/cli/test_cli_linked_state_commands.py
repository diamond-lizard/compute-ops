#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_commands.py
"""A command keeps the directory it found, however the link changes later."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import cli_rent_support
import cli_report_support
from link_support import linked, retargeting
from state_fixtures import bind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _stay() -> None:
    """Leave the link as it is."""


def _moving(folder: Path, real: Path) -> tuple[Path, Callable[[], None]]:
    """Return a link to ``real`` and the action which leads it elsewhere."""
    empty = folder / "empty"
    empty.mkdir(mode=0o700)
    link = linked(folder / "link", real)
    return link, retargeting(link, empty)


@dataclass
class _Renting(cli_rent_support.Machine):
    move: Callable[[], None] = _stay

    def read_key(self, entry: str) -> str:
        """Change the link as the credential is read."""
        self.move()
        return super().read_key(entry)


@dataclass
class _Reporting(cli_report_support.Machine):
    move: Callable[[], None] = _stay

    def read_key(self, entry: str) -> str:
        """Change the link as the credential is read."""
        self.move()
        return super().read_key(entry)


def test_a_rental_keeps_its_state(tmp_path: Path) -> None:
    machine = _Renting(tmp_path)
    link, machine.move = _moving(tmp_path, machine.rig.access.root)
    done = machine.run("vast:77", "--yes", state_dir=str(link))
    assert done.exit_code == 0, done.stderr
    assert machine.creates() == 1
    assert list((tmp_path / "empty").iterdir()) == []


def test_status_keeps_its_state(tmp_path: Path) -> None:
    (tmp_path / "s").mkdir()
    bound = bind(tmp_path / "s")
    link, move = _moving(tmp_path, bound.root)
    machine = _Reporting(tmp_path, link, proof=bound.account, move=move)
    done = machine.run("status", machine.config())
    assert done.exit_code == 0, done.stderr
    assert "Status report" in done.stdout
