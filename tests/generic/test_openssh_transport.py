"""Tests for the ssh and scp invocations: which key, which host, which operands."""

from pathlib import Path

import pytest
from fake_ssh import target

from compute_ops.core.checked_copy import download_command, upload_command
from compute_ops.core.openssh_options import (
    NO_REINTERPRETATION,
    OTHER_KEY_SOURCES,
    HostKeyTrust,
    ssh_command,
)

KNOWN_HOSTS = Path("/state/known-hosts/slot")
PINNED = HostKeyTrust.PINNED
REMOTE = "/root/in.txt"


def test_only_the_configured_key_and_known_hosts_file_decide() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    assert "/home/operator/.ssh/vast-ai" in command
    assert "IdentitiesOnly=yes" in command
    assert "PasswordAuthentication=no" in command
    assert f"UserKnownHostsFile={KNOWN_HOSTS}" in command


def test_a_connection_never_asks_and_probes_a_silent_peer() -> None:
    scp = upload_command(target(), KNOWN_HOSTS, Path("in.txt"), REMOTE)
    for command in (ssh_command(target(), KNOWN_HOSTS, PINNED, "true"), scp):
        assert "BatchMode=yes" in command
        assert "ServerAliveInterval=10" in command
        assert "ServerAliveCountMax=3" in command


def test_only_a_bootstrap_ssh_accepts_an_unknown_key_and_scp_never_does() -> None:
    first = ssh_command(target(), KNOWN_HOSTS, HostKeyTrust.BOOTSTRAP, "true")
    later = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    scp = download_command(target(), KNOWN_HOSTS, REMOTE)
    assert "StrictHostKeyChecking=accept-new" in first
    for command in (later, scp):
        assert "StrictHostKeyChecking=yes" in command
        assert "StrictHostKeyChecking=accept-new" not in command


def test_no_ambient_source_can_vouch_for_a_key_or_redirect_a_connection() -> None:
    scp = upload_command(target(), KNOWN_HOSTS, Path("in.txt"), REMOTE)
    ssh = [ssh_command(target(), KNOWN_HOSTS, trust, "true") for trust in HostKeyTrust]
    for command in (*ssh, scp):
        assert command[1:3] == ["-F", "/dev/null"]
        assert set(OTHER_KEY_SOURCES) <= set(command)
        assert set(NO_REINTERPRETATION) <= set(command)


def test_the_port_the_provider_handed_out_is_an_option_of_either_program() -> None:
    ssh = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    scp = download_command(target(), KNOWN_HOSTS, REMOTE)
    assert ssh[-2:] == ["root@ssh5.vast.ai", "true"]
    for command in (ssh, scp):
        assert "Port=10600" in command
        assert not {"-p", "-P"} & set(command)


def test_a_copy_uses_the_default_mode_and_ends_options_before_its_operands() -> None:
    up = upload_command(target(), KNOWN_HOSTS, Path("input.txt"), REMOTE)
    down = download_command(target(), KNOWN_HOSTS, REMOTE)
    assert up[-3:] == ["--", "./input.txt", "root@ssh5.vast.ai:/root/in.txt"]
    assert down[-3:] == ["--", "root@ssh5.vast.ai:/root/in.txt", "."]
    assert up[-4:-2] == down[-4:-2] == ["-s", "--"]
    assert not {"-O", "-T"} & set(up + down)


@pytest.mark.parametrize(
    ("given", "spelled"),
    [
        ("out.txt", "./out.txt"),
        ("-rf", "./-rf"),
        ("host:file", "./host:file"),
        (Path("rel/x"), "./rel/x"),
        ("./x", "./x"),
        ("../x", "../x"),
        ("/abs/a:b", "/abs/a:b"),
    ],
)
def test_a_local_destination_is_always_spelled_as_a_local_path(
    given: str | Path, spelled: str
) -> None:
    assert download_command(target(), KNOWN_HOSTS, REMOTE, given)[-1] == spelled
