#!/usr/bin/env python3
# Build and start the Ansible child process. Usage: used by run_playbook.
"""Command, environment and process for one playbook run."""

import json
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, distribution
from importlib.util import find_spec
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

type Runner = Callable[[Sequence[str], Mapping[str, str]], int]


def ansible_core_installed() -> bool:
    """Report whether this interpreter has ansible-core, without importing it."""
    if find_spec("ansible") is None:
        return False
    try:
        distribution("ansible-core")
    except PackageNotFoundError:
        return False
    return True


def child_environment(ambient: Mapping[str, str], config: Path) -> dict[str, str]:
    """Copy the environment with only the given Ansible configuration."""
    kept = {
        name: value
        for name, value in ambient.items()
        if not name.startswith(("ANSIBLE_", "_ANSIBLE_"))
    }
    return {**kept, "ANSIBLE_CONFIG": str(config)}


def child_command(playbook: Path, variables: Mapping[str, object]) -> list[str]:
    """Build the command for this interpreter; the playbook becomes absolute."""
    return [
        *(sys.executable, "-E", "-P", "-m", "ansible", "playbook"),
        # An absolute path can never be read as an option.
        str(playbook.absolute()),
        # The bridge adds instances in memory; localhost is all there is.
        *("-i", "localhost,"),
        *("--extra-vars", json.dumps(dict(variables), sort_keys=True)),
    ]


def run_child(command: Sequence[str], environment: Mapping[str, str]) -> int:
    """Run a command on the caller's streams and directory; return its status."""
    completed = subprocess.run(command, env=environment, check=False)  # noqa: S603
    return completed.returncode
