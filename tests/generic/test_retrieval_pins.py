#!/usr/bin/env python3
# Check reach commands exist only while the recorded pin is current.
"""Tests that reach commands exist only while the recorded pin proves current."""

import shlex
from dataclasses import replace
from typing import TYPE_CHECKING

from bootstrap_watch import no_grant_held
from pin_support import fingerprints, slot_file, write_key
from retrieval_support import KEY_PATH, RECORD, Pinned, pinned

from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.retrieval import instance_commands

if TYPE_CHECKING:
    from pathlib import Path

NO_COMMANDS = {"reach": None}


def commands_of(held: Pinned, record: dict[str, object] | None = None) -> object:
    """Ask for the instance's commands as status would."""
    seen = RECORD if record is None else record
    return instance_commands(KEY_PATH, held.lookup, held.identity, seen)


def test_a_usable_pin_gives_a_strict_command_on_its_own_slot_file(
    tmp_path: Path,
) -> None:
    held = pinned(tmp_path)
    before = observe(held.bound.root).inventory.names
    commands = instance_commands(KEY_PATH, held.lookup, held.identity, RECORD)
    reach = commands["reach"]
    assert reach is not None
    parts = shlex.split(reach)
    assert parts[parts.index("-i") + 1] == "/keys/to the machine"
    assert f"UserKnownHostsFile={slot_file(held.bound.root)}" in parts
    assert "StrictHostKeyChecking=yes" in parts
    assert "fetch" not in commands
    assert observe(held.bound.root).inventory.names == before


def test_an_instance_nothing_records_gives_no_command(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    other = ResourceId(held.identity.provider, "10")
    assert instance_commands(KEY_PATH, held.lookup, other, RECORD) == NO_COMMANDS


def test_an_unpinned_instance_gives_no_command(tmp_path: Path) -> None:
    assert commands_of(pinned(tmp_path, "none")) == NO_COMMANDS


def test_a_pin_still_pending_gives_no_command(tmp_path: Path) -> None:
    assert commands_of(pinned(tmp_path, "pending")) == NO_COMMANDS


def test_a_key_that_changed_in_the_file_gives_no_command(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    slot_file(held.bound.root).write_text("key SHA256:other\n", encoding="utf-8")
    assert commands_of(held) == NO_COMMANDS


def test_a_file_holding_several_keys_gives_no_command(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    write_key(slot_file(held.bound.root), "SHA256:second")
    assert commands_of(held) == NO_COMMANDS


def test_a_file_others_can_read_gives_no_command(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    slot_file(held.bound.root).chmod(0o644)
    assert commands_of(held) == NO_COMMANDS


def test_a_pin_for_an_old_endpoint_gives_no_command(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    moved = {"ssh_host": "proxy", "ssh_port": 101}
    assert commands_of(held, moved) == NO_COMMANDS


def test_no_grant_is_held_while_the_fingerprint_is_read(tmp_path: Path) -> None:
    held = pinned(tmp_path)
    root = held.bound.root

    def exclusive(path: Path) -> tuple[str, ...]:
        with writer(root) as owner:
            no_grant_held(owner)
        return fingerprints(path)

    lookup = replace(held.lookup, reader=exclusive)
    commands = instance_commands(KEY_PATH, lookup, held.identity, RECORD)
    assert commands["reach"] is not None
