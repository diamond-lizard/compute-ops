"""Tests for the rendered reach and fetch commands."""

import shlex
from pathlib import Path

from vast_engine.reach_commands import fetch_command, reach_command
from vast_engine.ssh_target import SshTarget

KEY = "/keys/my key"
HOSTS = "/state/host-keys/9"


def target() -> SshTarget:
    """Return one instance reached by a key whose path needs quoting."""
    return SshTarget(
        instance_vast_id=9,
        host="proxy.vast.ai",
        port=1234,
        private_key_path=Path(KEY),
    )


def test_reach_offers_only_the_configured_key() -> None:
    parts = shlex.split(reach_command(target(), Path(HOSTS)))
    assert parts[0] == "ssh"
    assert parts[parts.index("-i") + 1] == KEY
    assert "IdentitiesOnly=yes" in parts
    assert f"UserKnownHostsFile={HOSTS}" in parts


def test_reach_dials_the_proxied_address() -> None:
    parts = shlex.split(reach_command(target(), Path(HOSTS)))
    assert parts[parts.index("-p") + 1] == "1234"
    assert parts[-1] == "root@proxy.vast.ai"


def test_fetch_copies_the_run_output_back_here() -> None:
    parts = shlex.split(fetch_command(target(), Path(HOSTS), "/runs/out.wav"))
    assert parts[0] == "scp"
    assert parts[parts.index("-P") + 1] == "1234"
    assert parts[-2] == "root@proxy.vast.ai:/runs/out.wav"
    assert parts[-1] == "."
