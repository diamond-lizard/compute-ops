"""Tests for turning records into reach and fetch commands."""

import shlex
from pathlib import Path

from fake_client import scripted_client
from fake_preview import INSTANCE_ANSWER, areas, config, record_instance
from fake_transport import ScriptedTransport

from vast_engine.host_keys import known_hosts_dir
from vast_engine.http_types import HttpResponse
from vast_engine.retrieval import commands_for, commands_for_target, instance_commands
from vast_engine.ssh_target import SshTarget


def test_reach_uses_the_claiming_area_and_configured_key(tmp_path: Path) -> None:
    area = areas(tmp_path)[1]
    record_instance(area, 9)
    commands = instance_commands(
        config(), areas(tmp_path), 9, {"ssh_host": "proxy", "ssh_port": 100}
    )
    reach = commands["reach"]
    assert reach is not None
    parts = shlex.split(reach)
    assert parts[0] == "ssh"
    assert parts[parts.index("-i") + 1] == "/keys/to the machine"
    assert f"UserKnownHostsFile={known_hosts_dir(area) / '9'}" in parts
    assert "fetch" not in commands


def test_an_instance_no_record_claims_gives_no_commands(tmp_path: Path) -> None:
    commands = instance_commands(config(), areas(tmp_path), 9, {})
    assert commands == {"reach": None}


def test_target_copy_uses_the_explicit_remote_path(tmp_path: Path) -> None:
    target = SshTarget(9, "proxy", 100, config().ssh_private_key_path)
    hosts = tmp_path / "known_hosts"
    commands = commands_for_target(target, hosts, remote_path="/data/my report.csv")
    fetch = commands["fetch"]
    assert fetch is not None
    assert shlex.split(fetch)[-2:] == ["root@proxy:/data/my report.csv", "."]
    assert "fetch" not in commands_for_target(target, hosts, remote_path="")


def test_commands_for_looks_up_the_target_for_copying(tmp_path: Path) -> None:
    client = scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)]))
    commands = commands_for(client, config(), tmp_path, 9, remote_path="/data/summary")
    reach = commands["reach"]
    fetch = commands["fetch"]
    assert reach is not None
    assert fetch is not None
    assert shlex.split(reach)[-1] == "root@proxy"
    assert shlex.split(fetch)[-2] == "root@proxy:/data/summary"
