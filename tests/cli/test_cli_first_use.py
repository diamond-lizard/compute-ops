#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_first_use.py
"""A first rental creates state only for a proven owner who declares storage."""

import shutil
from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine
from test_cli_rent_admission import MOUNT, LiveMachine
from test_vast_rental_volumes import ROW
from vast_rental_wire_support import answer

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

DECLARATION = "No records were found"


def test_a_first_rental_declares_storage_even_with_advance_consent(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path, lambda _: "yes")
    root = tmp_path / "fresh"
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 0, done.stderr
    assert DECLARATION in done.stderr
    assert machine.creates() == 1
    assert (root / "active").is_dir()


@pytest.mark.parametrize("answer", [None, lambda _: "no"], ids=["no-tty", "no"])
def test_without_the_declaration_nothing_is_created(
    tmp_path: Path, answer: Callable[[str], str] | None
) -> None:
    machine = Machine(tmp_path, answer)
    root = tmp_path / "fresh"
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1
    assert "nothing was created" in done.stderr
    assert not root.exists()
    assert machine.rig.wire.requests == []


def test_an_unproven_owner_is_refused_without_a_question(tmp_path: Path) -> None:
    machine = Machine(tmp_path, prove=lambda _: None)
    root = tmp_path / "fresh"
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1
    assert "could not be shown to belong" in done.stderr
    assert DECLARATION not in done.stderr
    assert not root.exists()


def test_a_first_volume_rental_is_refused_after_state_is_created(
    tmp_path: Path,
) -> None:
    machine = LiveMachine(tmp_path, lambda _: "yes")
    root = tmp_path / "fresh"
    machine.wire.volumes = answer({"volumes": [ROW]})
    args = ("--volume", "vast:9", *MOUNT)
    done = machine.run("vast:77", *args, state_dir=str(root))
    assert done.exit_code == 1, done.stderr
    assert DECLARATION in done.stderr
    assert (root / "active").is_dir()
    assert "renting with existing volume vast:9 is not supported yet" in done.stderr
    assert "About to rent" not in done.stderr
    assert machine.creates() == 0


def test_a_lost_installation_is_never_recreated(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    active = machine.rig.access.root / "active"
    shutil.rmtree(active)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1
    assert DECLARATION not in done.stderr
    assert not active.exists()
    assert machine.creates() == 0
