"""Tests for turning a proven pin into reach and fetch commands."""

import shlex
from typing import TYPE_CHECKING

import pytest
from checked_provider import instance_at
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from retrieval_support import INSTANCE_ANSWER, KEY_PATH, pinned_in

from compute_ops.core.checked_copy import UnsafeCopyPathError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.restored_status import InstanceUnobservedError
from compute_ops.providers.vast.retrieval import commands_for, commands_for_target

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def target() -> SshTarget:
    """Return the instance the commands in these tests are for."""
    return SshTarget(ResourceId("vast", "9"), "proxy", 100, KEY_PATH)


def test_target_copy_uses_the_explicit_remote_path(tmp_path: Path) -> None:
    hosts = tmp_path / "known_hosts"
    commands = commands_for_target(target(), hosts, remote_path="/data/my: report.csv")
    fetch = commands["fetch"]
    assert fetch is not None
    assert shlex.split(fetch)[-2:] == ["root@proxy:/data/my: report.csv", "."]
    assert "fetch" not in commands_for_target(target(), hosts, remote_path="")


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


def test_commands_for_looks_up_the_target_for_copying(installed_bound: Bound) -> None:
    held = pinned_in(installed_bound)
    client = scripted_client(
        ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER.encode())])
    )
    run = report_run(client, None)
    commands = commands_for(
        run, KEY_PATH, held.lookup, held.identity, remote_path="/data/summary"
    )
    reach = commands["reach"]
    fetch = commands["fetch"]
    assert reach is not None
    assert fetch is not None
    assert shlex.split(reach)[-1] == "root@proxy"
    assert shlex.split(fetch)[-2] == "root@proxy:/data/summary"


def test_an_inexact_endpoint_gives_no_ordinary_command(installed_bound: Bound) -> None:
    held = pinned_in(installed_bound)
    transport = ScriptedTransport([ok(instance_at("Proxy", 100))])
    run = report_run(scripted_client(transport), None)
    with pytest.raises(InstanceUnobservedError):
        commands_for(run, KEY_PATH, held.lookup, held.identity, "/data/summary")
