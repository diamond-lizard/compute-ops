#!/usr/bin/env python3
# Run one trusted playbook with the packaged configuration.
"""Run one playbook as a child process, leaving its streams untouched."""

import os
from typing import TYPE_CHECKING

from compute_ops.ansible.launch import (
    ansible_core_installed,
    child_command,
    child_environment,
    run_child,
)
from compute_ops.ansible.resources import ansible_resources

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from compute_ops.ansible.launch import Runner

_BRIDGE_VARIABLE = "compute_ops_add_host"


class AnsibleMissingError(RuntimeError):
    """The optional Ansible dependency is not installed."""


def _refuse_overrides(variables: Mapping[str, object]) -> None:
    """Raise ValueError for variables that would replace managed settings."""
    refused = sorted(
        name
        for name in variables
        if name.startswith("ansible_") or name == _BRIDGE_VARIABLE
    )
    if refused:
        message = f"reserved extra variables: {', '.join(refused)}"
        raise ValueError(message)


def run_playbook(
    playbook: Path,
    extra_vars: Mapping[str, object],
    *,
    runner: Runner = run_child,
    environ: Mapping[str, str] | None = None,
    installed: Callable[[], bool] = ansible_core_installed,
) -> int:
    """Run a trusted playbook and return its exit status unchanged.

    The child uses the packaged configuration and sees no ambient Ansible
    variable. ``compute_ops_add_host`` names the packaged bridge.

    Raises:
        ValueError: a variable name is reserved.
        AnsibleMissingError: the ``ansible`` extra is not installed.
        FileNotFoundError: the installed content is incomplete.

    """
    _refuse_overrides(extra_vars)
    if not installed():
        message = "Ansible is not installed; install compute-ops[ansible]"
        raise AnsibleMissingError(message)
    ambient = os.environ if environ is None else environ
    with ansible_resources() as resources:
        variables = {**extra_vars, _BRIDGE_VARIABLE: str(resources.add_host)}
        return runner(
            child_command(playbook, variables),
            child_environment(ambient, resources.config),
        )
