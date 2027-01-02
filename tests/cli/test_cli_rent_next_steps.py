#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_next_steps.py
"""A failed report names reconcile and the configuration to repeat, once each."""

from typing import TYPE_CHECKING

from cli_rent_support import Machine
from test_cli_rent_closing import RECONCILE, repeat
from test_cli_rent_stopped_work import Undeletable

if TYPE_CHECKING:
    from pathlib import Path


def test_a_failed_cleanup_says_each_step_once(tmp_path: Path) -> None:
    wire = Undeletable()
    machine = Machine(tmp_path, wire=wire)
    machine.rig.ssh.up = False
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert len(wire.sent("DELETE")) == 1
    assert "could not be confirmed here: check the Vast console first" in done.stderr
    forget = "record still kept of it with `compute-ops forget --instance vast:4242`."
    assert done.stderr.count(forget) == 1
    lines = done.stderr.splitlines()
    assert lines.count(RECONCILE) == 1
    assert lines.count(repeat(tmp_path / "config.yml")) == 1


def test_an_interrupted_rental_names_both(tmp_path: Path) -> None:
    def interrupt(_: str) -> str:
        raise KeyboardInterrupt

    done = Machine(tmp_path, interrupt).run("vast:77")
    assert done.exit_code == 1
    lines = done.stderr.splitlines()
    assert lines.count(RECONCILE) == 1
    assert lines.count(repeat(tmp_path / "config.yml")) == 1


def test_a_ready_rental_names_the_configuration_file_only(tmp_path: Path) -> None:
    done = Machine(tmp_path).run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert done.stdout.splitlines()[-1] == repeat(tmp_path / "config.yml")
    assert "reconcile" not in done.stdout
