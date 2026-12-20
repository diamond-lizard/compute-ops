"""Tests for the rendered reach and fetch commands."""

import shlex
from pathlib import Path

from compute_ops.core.reach_commands import fetch_command, reach_command
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.ssh_target import SshTarget

KEY = "/keys/my key"
HOSTS = "/state/known-hosts/slot"


def target() -> SshTarget:
    """Return one instance reached by a key whose path needs quoting."""
    return SshTarget(
        instance=ResourceId("vast", "9"),
        host="proxy.vast.ai",
        port=1234,
        private_key_path=Path(KEY),
    )


def reach_parts() -> list[str]:
    """Return the words of the reach command for a proven known-hosts path."""
    reach = reach_command(target(), Path(HOSTS))
    assert reach is not None
    return shlex.split(reach)


def test_reach_offers_only_the_configured_key() -> None:
    parts = reach_parts()
    assert parts[0] == "ssh"
    assert parts[parts.index("-i") + 1] == KEY
    assert "IdentitiesOnly=yes" in parts
    assert f"UserKnownHostsFile={HOSTS}" in parts


def test_reach_never_accepts_an_unknown_host_key() -> None:
    parts = reach_parts()
    assert "StrictHostKeyChecking=yes" in parts
    assert "StrictHostKeyChecking=accept-new" not in parts


def test_reach_dials_the_proxied_address() -> None:
    parts = reach_parts()
    assert parts[parts.index("-p") + 1] == "1234"
    assert parts[-1] == "root@proxy.vast.ai"


def test_fetch_copies_the_run_output_back_here() -> None:
    fetch = fetch_command(target(), Path(HOSTS), "/runs/out.wav")
    assert fetch is not None
    parts = shlex.split(fetch)
    assert parts[0] == "scp"
    assert parts[parts.index("-P") + 1] == "1234"
    assert "StrictHostKeyChecking=yes" in parts
    assert parts[-2] == "root@proxy.vast.ai:/runs/out.wav"
    assert parts[-1] == "."


def test_without_a_proven_pin_there_is_no_command_and_no_path() -> None:
    assert reach_command(target(), None) is None
    assert fetch_command(target(), None, "/runs/out.wav") is None
