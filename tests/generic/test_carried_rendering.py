#!/usr/bin/env python3
# Check a pin carried through a restore is shown only as strict saved commands.
"""Ordinary pins keep rendering; carried ones appear only through restored commands."""

import shlex
from typing import TYPE_CHECKING

from checked_support import kept_pin
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from retrieval_support import INSTANCE_ANSWER, RECORD, config

from compute_ops.core.reconcile_types import ResourceView
from compute_ops.core.usable_known_hosts import usable_known_hosts
from compute_ops.providers.base.ssh_target import SshTarget
from compute_ops.providers.vast.retrieval import commands_for, instance_commands
from compute_ops.providers.vast.status_view import instance_status

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

VIEW = ResourceView("instance", "label", vast_id=9, machine_id=1)


def _target(held: Pinned) -> SshTarget:
    """Name the instance at the endpoint its pin was recorded for."""
    return SshTarget(held.identity, "proxy", 100, config().ssh_private_key_path)


def test_an_ordinary_pin_still_gives_a_strict_command(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    commands = instance_commands(config(), held.lookup, held.identity, RECORD)
    assert "StrictHostKeyChecking=yes" in str(commands["reach"])
    assert usable_known_hosts(held.lookup, _target(held)) is not None


def test_the_ordinary_renderers_never_turn_a_carried_pin_into_a_command(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    rendered = instance_commands(config(), held.lookup, held.identity, RECORD)
    assert rendered == {"reach": None}
    assert usable_known_hosts(held.lookup, _target(held)) is None


def test_status_and_retrieval_show_a_carried_pin_only_as_strict_saved_commands(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    row = instance_status(client, config(), held.lookup, VIEW, 0)
    assert shlex.split(str(row["reach"]))[:3] == ["ssh", "-F", "/dev/null"]
    assert row["endpoint_check"] == "unverified"
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    found = commands_for(client, config(), held.lookup, held.identity, "/data/report")
    assert shlex.split(str(found["fetch"]))[:3] == ["scp", "-F", "/dev/null"]
    assert found["endpoint_check"] == "unverified"


def test_status_still_shows_an_ordinary_pin_command(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    client = scripted_client(ScriptedTransport([ok(INSTANCE_ANSWER)]))
    row = instance_status(client, config(), held.lookup, VIEW, 0)
    assert "StrictHostKeyChecking=yes" in str(row["reach"])
