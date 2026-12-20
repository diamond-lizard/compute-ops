#!/usr/bin/env python3
# Exercise static client isolation on disposable import graphs with make pytest.
"""Protect the injected-key boundary without banning the setup composition root."""

from typing import TYPE_CHECKING, Final

import pytest
from import_fixtures import check_tree

if TYPE_CHECKING:
    from pathlib import Path

_PACKAGE: Final = "compute_ops.providers.vast"
_ROOT: Final = "src/compute_ops/providers/vast"
_MODULE: Final = f"{_PACKAGE}.vast_client"
_CLIENT: Final = f"{_ROOT}/vast_client.py"


@pytest.mark.parametrize(
    ("source", "forbidden"),
    [
        (
            "from .credentials import read_api_key as read",
            "compute_ops.providers.vast.credentials",
        ),
        (
            "from compute_ops.providers.vast import credentials as store",
            "compute_ops.providers.vast.credentials",
        ),
        (
            "from compute_ops.core.command_runner import run_command",
            "compute_ops.core.command_runner",
        ),
        ("import subprocess as commands", "subprocess"),
    ],
)
def test_client_cannot_acquire_credentials_through_a_helper(
    tmp_path: Path,
    source: str,
    forbidden: str,
) -> None:
    files = {
        _CLIENT: "from . import helper",
        f"{_ROOT}/helper.py": f"def build():\n    {source}\n",
        f"{_ROOT}/credentials.py": "",
        "src/compute_ops/core/command_runner.py": "",
    }
    (issue,) = check_tree(tmp_path, files)
    assert f"{_MODULE} -> {_PACKAGE}.helper -> {forbidden}" in issue


def test_direct_import_cannot_bypass_the_injected_key(tmp_path: Path) -> None:
    files = {
        _CLIENT: "import compute_ops.providers.vast.credentials as store",
        f"{_ROOT}/credentials.py": "",
    }
    (issue,) = check_tree(tmp_path, files)
    assert f"{_MODULE} -> {_PACKAGE}.credentials" in issue


def test_importing_the_client_cannot_launch_commands_via_its_package(
    tmp_path: Path,
) -> None:
    files = {_CLIENT: "", f"{_ROOT}/__init__.py": "from subprocess import run"}
    (issue,) = check_tree(tmp_path, files)
    assert f"{_PACKAGE} -> subprocess" in issue


def test_setup_may_supply_a_credential_to_the_client(tmp_path: Path) -> None:
    files = {
        _CLIENT: "from . import http_transport",
        f"{_ROOT}/http_transport.py": "",
        f"{_ROOT}/setup.py": "from . import credentials, vast_client",
        f"{_ROOT}/credentials.py": "from compute_ops.core import command_runner",
        "src/compute_ops/core/command_runner.py": "import subprocess",
    }
    assert not check_tree(tmp_path, files)
