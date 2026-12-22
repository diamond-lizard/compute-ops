#!/usr/bin/env python3
# Check the packaged Ansible content. Usage: run through pytest.
"""The packaged tree is complete, strict and lives as long as its context."""

import shutil
import subprocess
import sys
from configparser import ConfigParser
from pathlib import Path

import pytest

from compute_ops.ansible import AnsibleResources, ansible_resources
from compute_ops.ansible.resources import check_complete

SOURCE = Path(__file__).resolve().parents[2] / "src"
CHILD = """
import sys
sys.path.insert(0, sys.argv[1])
from compute_ops.ansible import ansible_resources
with ansible_resources() as resources:
    role = resources.roles / "system_packages" / "tasks" / "main.yml"
    held = [resources.config, resources.add_host, role]
    assert all(path.is_file() for path in held)
assert not any(path.exists() for path in held)
"""


def test_the_configuration_finds_the_roles_and_stays_strict() -> None:
    with ansible_resources() as resources:
        settings = ConfigParser()
        settings.read_string(resources.config.read_text(encoding="utf-8"))
        roles = resources.config.parent / settings["defaults"]["roles_path"]
        assert roles == resources.roles
        assert (roles / "system_packages" / "meta" / "main.yml").is_file()
        assert settings.getboolean("defaults", "host_key_checking")
        assert "IdentitiesOnly=yes" in settings["ssh_connection"]["ssh_args"]


def test_archived_content_lasts_as_long_as_the_context(tmp_path: Path) -> None:
    archive = shutil.make_archive(str(tmp_path / "library"), "zip", root_dir=SOURCE)
    command = [sys.executable, "-I", "-B", "-c", CHILD, archive]
    environment = {"HOME": str(tmp_path), "TMPDIR": str(tmp_path)}
    subprocess.run(command, cwd=tmp_path, env=environment, check=True)  # noqa: S603


@pytest.mark.parametrize("missing", ["ansible.cfg", "add_host.yml", "roles"])
def test_incomplete_content_is_refused(missing: str, tmp_path: Path) -> None:
    content = AnsibleResources(
        config=tmp_path / "ansible.cfg",
        add_host=tmp_path / "add_host.yml",
        roles=tmp_path / "roles",
    )
    content.config.touch()
    content.add_host.touch()
    content.roles.mkdir()
    check_complete(content)
    if missing == "roles":
        content.roles.rmdir()
    else:
        (tmp_path / missing).unlink()
    with pytest.raises(FileNotFoundError, match=missing):
        check_complete(content)
