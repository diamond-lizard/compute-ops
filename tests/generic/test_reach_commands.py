"""Tests for the rendered reach and fetch commands."""

import shlex
from dataclasses import replace
from pathlib import Path

import pytest

from compute_ops.core.openssh_options import NO_REINTERPRETATION
from compute_ops.core.reach_commands import fetch_command, reach_command
from compute_ops.core.unverified_pin import UnverifiedPinError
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
    assert "Port=1234" in parts
    assert "-p" not in parts
    assert parts[-1] == "root@proxy.vast.ai"


def test_fetch_copies_the_run_output_back_here() -> None:
    fetch = fetch_command(target(), Path(HOSTS), "/runs/out.wav")
    assert fetch is not None
    parts = shlex.split(fetch)
    assert parts[0] == "scp"
    assert "Port=1234" in parts
    assert not {"-p", "-P", "-O", "-T"} & set(parts)
    assert parts[-4:-2] == ["-s", "--"]
    assert "StrictHostKeyChecking=yes" in parts
    assert parts[-3:] == ["--", "root@proxy.vast.ai:/runs/out.wav", "."]


def test_reach_and_fetch_read_no_ambient_configuration() -> None:
    fetch = fetch_command(target(), Path(HOSTS), "/runs/out.wav")
    assert fetch is not None
    for parts in (reach_parts(), shlex.split(fetch)):
        assert parts[1:3] == ["-F", "/dev/null"]
        assert set(NO_REINTERPRETATION) <= set(parts)


@pytest.mark.parametrize(
    "bad",
    [
        replace(target(), user="-oProxyCommand=x"),
        replace(target(), user="bad user"),
        replace(target(), host="-oProxyCommand=x"),
        replace(target(), host="a b"),
        replace(target(), port=0),
    ],
)
def test_no_command_is_rendered_for_a_destination_that_could_be_an_option(
    bad: SshTarget,
) -> None:
    with pytest.raises(UnverifiedPinError):
        reach_command(bad, Path(HOSTS))
    with pytest.raises(UnverifiedPinError):
        fetch_command(bad, Path(HOSTS), "/runs/out.wav")


def test_without_a_proven_pin_there_is_no_command_and_no_path() -> None:
    assert reach_command(target(), None) is None
    assert fetch_command(target(), None, "/runs/out.wav") is None
