#!/usr/bin/env python3
# Check a pin carried through a restore is shown only as strict saved commands.
"""Ordinary pins keep rendering; carried ones appear only through restored commands."""

import shlex
from typing import TYPE_CHECKING

from checked_support import kept_pin
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from retrieval_support import INSTANCE_ANSWER, KEY_PATH

from compute_ops.core.reconcile_types import ResourceView
from compute_ops.core.usable_known_hosts import usable_known_hosts
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.retrieval import commands_for, commands_for_target
from compute_ops.providers.vast.status_view import instance_status

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

VIEW = ResourceView(ResourceKind.INSTANCE, "label", ResourceId("vast", "9"), 1)


def _target(held: Pinned) -> SshTarget:
    """Name the instance at the endpoint its pin was recorded for."""
    return SshTarget(held.identity, "proxy", 100, KEY_PATH)


def test_an_ordinary_pin_still_gives_a_strict_command(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    run = report_run(client, None)
    commands = commands_for(run, KEY_PATH, held.lookup, held.identity)
    assert "StrictHostKeyChecking=yes" in str(commands["reach"])
    assert usable_known_hosts(held.lookup, _target(held)) is not None


def test_the_ordinary_renderers_never_turn_a_carried_pin_into_a_command(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    known = usable_known_hosts(held.lookup, _target(held))
    assert known is None
    assert commands_for_target(_target(held), known) == {"reach": None}


def test_status_and_retrieval_show_a_carried_pin_only_as_strict_saved_commands(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    row = instance_status(report_run(client, None), KEY_PATH, held.lookup, VIEW, 0)
    assert shlex.split(str(row["reach"]))[:3] == ["ssh", "-F", "/dev/null"]
    assert row["endpoint_check"] == "unverified"
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    run = report_run(client, None)
    found = commands_for(run, KEY_PATH, held.lookup, held.identity, "/data/report")
    assert shlex.split(str(found["fetch"]))[:3] == ["scp", "-F", "/dev/null"]
    assert found["endpoint_check"] == "unverified"


def test_status_still_shows_an_ordinary_pin_command(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    row = instance_status(report_run(client, None), KEY_PATH, held.lookup, VIEW, 0)
    assert "StrictHostKeyChecking=yes" in str(row["reach"])
