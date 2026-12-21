"""Tests for reach and copy commands built around an explicit target."""

import shlex
from typing import TYPE_CHECKING

import pytest
from retrieval_support import KEY_PATH

from compute_ops.core.checked_copy import UnsafeCopyPathError
from compute_ops.core.reach_commands import commands_for_target
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.ssh_target import SshTarget

if TYPE_CHECKING:
    from pathlib import Path


def target() -> SshTarget:
    """Return the instance the commands in these tests are for."""
    return SshTarget(ResourceId("vast", "9"), "proxy", 100, KEY_PATH)


def test_no_copy_is_offered_unless_a_remote_path_is_given(tmp_path: Path) -> None:
    hosts = tmp_path / "known_hosts"
    assert set(commands_for_target(target(), hosts)) == {"reach"}
    assert set(commands_for_target(target(), hosts, remote_path="")) == {"reach"}


def test_target_copy_uses_the_explicit_remote_path_as_one_word(
    tmp_path: Path,
) -> None:
    hosts = tmp_path / "known_hosts"
    commands = commands_for_target(target(), hosts, remote_path="/data/my: report.csv")
    fetch = commands["fetch"]
    assert fetch is not None
    words = shlex.split(fetch)
    assert words[-2:] == ["root@proxy:/data/my: report.csv", "."]
    assert "StrictHostKeyChecking=yes" in words
    assert f"UserKnownHostsFile={hosts}" in words


def test_reach_trusts_only_the_given_pin_file(tmp_path: Path) -> None:
    hosts = tmp_path / "known_hosts"
    reach = commands_for_target(target(), hosts)["reach"]
    assert reach is not None
    words = shlex.split(reach)
    assert f"UserKnownHostsFile={hosts}" in words
    assert words[words.index("-i") + 1] == str(KEY_PATH)
    assert words[-1] == "root@proxy"


@pytest.mark.parametrize(
    "path",
    [
        "data/a",
        "~/a",
        "/d/*",
        "/d/a?b",
        "/d/[a]",
        "/d/{a,b}",
        "/d/a\\b",
        "/d/a\nb",
        "/d/a\0b",
    ],
)
def test_copy_back_refuses_a_path_the_server_could_expand(
    tmp_path: Path, path: str
) -> None:
    with pytest.raises(UnsafeCopyPathError):
        commands_for_target(target(), tmp_path / "known_hosts", remote_path=path)


def test_a_target_without_a_proven_pin_has_no_commands_at_all(
    tmp_path: Path,
) -> None:
    commands = commands_for_target(target(), None, remote_path="/data/summary")
    assert commands == {"reach": None, "fetch": None}
    assert list(tmp_path.iterdir()) == []
