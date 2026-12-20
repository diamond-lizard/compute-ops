"""Tests for the ssh invocation itself: which key, which host, which options."""

from pathlib import Path

from fake_ssh import target

from compute_ops.core.openssh_options import HostKeyTrust, scp_command, ssh_command

KNOWN_HOSTS = Path("/state/known-hosts/slot")
PINNED = HostKeyTrust.PINNED


def test_only_the_configured_key_is_ever_offered() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    assert "-i" in command
    assert "/home/operator/.ssh/vast-ai" in command
    assert "IdentitiesOnly=yes" in command
    assert "PasswordAuthentication=no" in command


def test_a_connection_never_stops_to_ask_a_question() -> None:
    assert "BatchMode=yes" in ssh_command(target(), KNOWN_HOSTS, PINNED, "true")


def test_a_connection_probes_a_silent_peer_rather_than_waiting_forever() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    assert "ServerAliveInterval=10" in command
    assert "ServerAliveCountMax=3" in command


def test_a_file_copy_probes_a_silent_peer_the_same_way() -> None:
    source = Path("in.txt")
    command = scp_command(target(), KNOWN_HOSTS, PINNED, source, "/root/in.txt")
    assert "ServerAliveInterval=10" in command
    assert "ServerAliveCountMax=3" in command


def test_the_supplied_known_hosts_file_is_the_one_checked_against() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    assert f"UserKnownHostsFile={KNOWN_HOSTS}" in command


def test_only_the_bootstrap_mode_accepts_an_unknown_key() -> None:
    first = ssh_command(target(), KNOWN_HOSTS, HostKeyTrust.BOOTSTRAP, "true")
    later = ssh_command(target(), KNOWN_HOSTS, PINNED, "true")
    assert "StrictHostKeyChecking=accept-new" in first
    assert "StrictHostKeyChecking=yes" in later
    assert "StrictHostKeyChecking=accept-new" not in later


def test_no_other_source_can_vouch_for_a_host_key_in_either_trust_mode() -> None:
    source = Path("in.txt")
    for trust in HostKeyTrust:
        ssh = ssh_command(target(), KNOWN_HOSTS, trust, "true")
        scp = scp_command(target(), KNOWN_HOSTS, trust, source, "/root/in.txt")
        for command in (ssh, scp):
            assert "GlobalKnownHostsFile=none" in command
            assert "KnownHostsCommand=none" in command
            assert "UpdateHostKeys=no" in command


def test_the_port_the_provider_handed_out_is_the_one_used() -> None:
    assert ssh_command(target(), KNOWN_HOSTS, PINNED, "true")[-4:] == [
        "-p",
        "10600",
        "root@ssh5.vast.ai",
        "true",
    ]


def test_copying_a_file_spells_the_port_the_way_scp_expects() -> None:
    source = Path("input.txt")
    command = scp_command(target(), KNOWN_HOSTS, PINNED, source, "/root/in.txt")
    assert "-P" in command
    assert command[-1] == "root@ssh5.vast.ai:/root/in.txt"
