#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_config_path.py
"""The configuration file to repeat is resolved before anything is rented."""

import json
from pathlib import Path, PosixPath
from typing import TYPE_CHECKING, NoReturn, Self, cast

import click
import pytest
from cli_rent_config import settings
from cli_rent_support import Machine
from cli_rent_wire import RentWire
from test_cli_rent_closing import repeat
from test_cli_rent_stopped_work import Undeletable

from compute_ops.cli.rent import rent_instance_command
from compute_ops.cli.rent_run import run_rent

if TYPE_CHECKING:
    from compute_ops.cli.rent_values import RentValues


class Resolvable(PosixPath):
    """Fail to resolve once the working directory is gone."""

    lost: list[bool]

    def absolute(self) -> Self:
        """Fail as a relative path would; the resolved copy needs no directory."""
        if self.lost:
            message = "the working directory is gone"
            raise FileNotFoundError(message)
        resolved = self.with_segments(self)
        resolved.lost = []
        return resolved


@pytest.mark.parametrize("ready", [True, False], ids=["handoff", "failure"])
def test_a_directory_lost_while_renting_keeps_the_report(
    tmp_path: Path, *, ready: bool
) -> None:
    lost: list[bool] = []
    wire = RentWire() if ready else Undeletable()
    wire.during = lambda: lost.append(True)
    machine = Machine(tmp_path, wire=wire)
    machine.rig.ssh.up = ready
    path = tmp_path / "config.yml"
    config = settings(machine.rig.access.root, tmp_path / "key")
    path.write_text(json.dumps(config), encoding="utf-8")
    words = ["vast:77", "--yes", "--config-file", str(path)]
    values = rent_instance_command().make_context("rent-instance", words).params
    chosen = values["config_file"] = Resolvable(path)
    chosen.lost = lost
    if ready:
        said = run_rent(machine.host, cast("RentValues", values))
    else:
        with pytest.raises(click.ClickException) as caught:
            run_rent(machine.host, cast("RentValues", values))
        said = caught.value.message
    assert lost
    assert repeat(path) in said.splitlines()


def _no_machine() -> NoReturn:
    pytest.fail("no machine may be opened once the path cannot be resolved")


def test_a_directory_already_gone_is_refused_before_renting() -> None:
    path = Path("config.yml")
    words = ["vast:77", "--yes", "--config-file", str(path)]
    values = rent_instance_command().make_context("rent-instance", words).params
    chosen = values["config_file"] = Resolvable(path)
    chosen.lost = [True]
    with pytest.raises(click.ClickException) as caught:
        run_rent(_no_machine, cast("RentValues", values))
    assert caught.value.message == (
        "Cannot resolve the --config-file path config.yml: the working directory "
        "is gone. Nothing was rented"
    )
