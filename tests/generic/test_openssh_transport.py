"""Tests for the ssh invocation itself: which key, which host, which options."""

from pathlib import Path

from fake_ssh import target

from vast_engine.command_runner import CommandResult
from vast_engine.openssh_options import scp_command, ssh_command
from vast_engine.openssh_transport import OpenSshTransport, detach
from vast_engine.ssh_diagnosis import diagnose
from vast_engine.ssh_fingerprints import fingerprint_in
from vast_engine.ssh_transport import Reachability

KNOWN_HOSTS = Path("/state/known-hosts/4242")


def test_only_the_configured_key_is_ever_offered() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, "true")
    assert "-i" in command
    assert "/home/operator/.ssh/vast-ai" in command
    assert "IdentitiesOnly=yes" in command
    assert "PasswordAuthentication=no" in command


def test_a_connection_never_stops_to_ask_a_question() -> None:
    assert "BatchMode=yes" in ssh_command(target(), KNOWN_HOSTS, "true")


def test_a_connection_probes_a_silent_peer_rather_than_waiting_forever() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, "true")
    assert "ServerAliveInterval=10" in command
    assert "ServerAliveCountMax=3" in command


def test_a_file_copy_probes_a_silent_peer_the_same_way() -> None:
    command = scp_command(target(), KNOWN_HOSTS, Path("in.txt"), "/root/in.txt")
    assert "ServerAliveInterval=10" in command
    assert "ServerAliveCountMax=3" in command


def test_each_instance_is_checked_against_its_own_known_hosts_file() -> None:
    command = ssh_command(target(), KNOWN_HOSTS, "true")
    assert f"UserKnownHostsFile={KNOWN_HOSTS}" in command
    assert "StrictHostKeyChecking=accept-new" in command


def test_the_port_vast_ai_handed_out_is_the_one_used() -> None:
    assert ssh_command(target(), KNOWN_HOSTS, "true")[-4:] == [
        "-p",
        "10600",
        "root@ssh5.vast.ai",
        "true",
    ]


def test_copying_a_file_spells_the_port_the_way_scp_expects() -> None:
    command = scp_command(target(), KNOWN_HOSTS, Path("input.txt"), "/root/in.txt")
    assert "-P" in command
    assert command[-1] == "root@ssh5.vast.ai:/root/in.txt"


def test_a_detached_command_outlives_the_connection_that_started_it() -> None:
    wrapped = detach("speakjump4 --input in.txt")
    assert wrapped.startswith("nohup setsid sh -c ")
    assert wrapped.endswith("&")
    assert "</dev/null >/dev/null 2>&1" in wrapped


def test_a_refused_key_is_told_apart_from_an_instance_still_booting() -> None:
    refused = diagnose(CommandResult(255, "", "Permission denied (publickey)."))
    said = "ssh: connect to host: Connection refused"
    booting = diagnose(CommandResult(255, "", said))
    assert refused.outcome is Reachability.REFUSED
    assert booting.outcome is Reachability.UNREACHABLE


def test_a_changed_host_key_is_its_own_outcome() -> None:
    said = "@@@@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @@@@"
    assert diagnose(CommandResult(255, "", said)).outcome is Reachability.KEY_CHANGED


def test_an_unfamiliar_complaint_counts_as_not_ready_rather_than_hopeless() -> None:
    puzzling = diagnose(CommandResult(255, "", "kex_exchange_identification: banner"))
    assert puzzling.outcome is Reachability.UNREACHABLE


def test_a_fingerprint_is_read_out_of_what_ssh_keygen_prints() -> None:
    printed = ["256 SHA256:abcdef ssh5.vast.ai (ED25519)"]
    assert fingerprint_in(printed) == "SHA256:abcdef"
    assert fingerprint_in(["nothing useful"]) == ""


def test_a_probe_asks_for_nothing_more_than_a_connection(tmp_path: Path) -> None:
    asked: list[list[str]] = []

    def run(command: list[str]) -> CommandResult:
        asked.append(list(command))
        return CommandResult(255, "", "Connection refused")

    transport = OpenSshTransport(tmp_path, run)  # type: ignore[arg-type]
    assert transport.probe(target()).outcome is Reachability.UNREACHABLE
    assert asked[0][-1] == "true"
