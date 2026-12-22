#!/usr/bin/env python3
# Check how a playbook run is assembled. Usage: run through pytest.
"""The child gets the packaged content; reserved and missing cases refuse."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from compute_ops.ansible import AnsibleMissingError, run_playbook

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


@dataclass
class Recorder:
    """Stand in for the child process and keep what it was given."""

    status: int = 0
    command: list[str] = field(default_factory=list)
    environment: dict[str, str] = field(default_factory=dict)

    def __call__(self, command: Sequence[str], environment: Mapping[str, str]) -> int:
        """Record the request while the packaged files must still exist."""
        self.command = list(command)
        self.environment = dict(environment)
        assert Path(environment["ANSIBLE_CONFIG"]).is_file()
        variables = json.loads(command[-1])
        assert Path(variables["compute_ops_add_host"]).is_file()
        return self.status


def test_a_run_passes_variables_and_keeps_the_exit_status() -> None:
    child = Recorder(status=4)
    before = Path.cwd()
    status = run_playbook(
        Path("site.yml"),
        {"a": [1]},
        runner=child,
        environ={"HOME": "/home/operator", "ANSIBLE_ROLES_PATH": "/elsewhere"},
        installed=lambda: True,
    )
    assert status == 4
    assert str(before / "site.yml") in child.command
    assert json.loads(child.command[-1])["a"] == [1]
    assert set(child.environment) == {"HOME", "ANSIBLE_CONFIG"}
    assert Path.cwd() == before


@pytest.mark.parametrize(
    "name", ["ansible_host", "ansible_ssh_common_args", "compute_ops_add_host"]
)
def test_a_managed_variable_cannot_be_overridden(name: str) -> None:
    child = Recorder()
    with pytest.raises(ValueError, match=name):
        run_playbook(
            Path("site.yml"), {name: "x"}, runner=child, installed=lambda: True
        )
    assert child.command == []


def test_a_missing_extra_is_named_before_anything_starts() -> None:
    child = Recorder()
    with pytest.raises(AnsibleMissingError, match=r"compute-ops\[ansible\]"):
        run_playbook(Path("site.yml"), {}, runner=child, installed=lambda: False)
    assert child.command == []
