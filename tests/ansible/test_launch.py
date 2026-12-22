#!/usr/bin/env python3
# Check the Ansible child's command and environment. Usage: run through pytest.
"""Ambient settings are dropped and a playbook is never read as an option."""

import sys
from pathlib import Path

from compute_ops.ansible.launch import child_command, child_environment, run_child


def test_ambient_ansible_settings_are_replaced() -> None:
    ambient = {
        "HOME": "/home/operator",
        "ANSIBLE_CONFIG": "/elsewhere/ansible.cfg",
        "ANSIBLE_SSH_ARGS": "-o StrictHostKeyChecking=no",
        "ANSIBLE_ROLES_PATH": "/elsewhere/roles",
        "_ANSIBLE_INTERNAL": "x",
    }
    original = dict(ambient)
    assert child_environment(ambient, Path("/packaged/ansible.cfg")) == {
        "HOME": "/home/operator",
        "ANSIBLE_CONFIG": "/packaged/ansible.cfg",
    }
    assert ambient == original


def test_a_dash_leading_playbook_is_not_an_option() -> None:
    command = child_command(Path("--check"), {})
    assert command[:6] == [
        *(sys.executable, "-E", "-P", "-m", "ansible", "playbook"),
    ]
    assert command[6] == str(Path.cwd() / "--check")
    assert "--check" not in command


def test_the_real_runner_returns_the_exit_status() -> None:
    assert run_child([sys.executable, "-c", "raise SystemExit(7)"], {}) == 7
