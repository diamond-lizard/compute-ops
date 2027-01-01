#!/usr/bin/env python3
# Check host-key recording needs an independent fingerprint typed at a terminal.
"""Real state and pin files; the wire, operator and SSH tools are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_key_support import KEY, PRESENTED, Tools, pinning
from fake_transport import ScriptedTransport, ok
from pin_support import slot_file
from record_host_key_fixtures import bare

from compute_ops.cli.resource_action_records import record_command

if TYPE_CHECKING:
    from pathlib import Path


def test_a_verified_key_is_pinned_after_both_questions(tmp_path: Path) -> None:
    this = bare(tmp_path)
    at = pinning(this, tmp_path, Tools("ed25519"), KEY, "", "yes")
    done = at.invoke(record_command, "vast:9")
    assert done.exit_code == 0, done.stderr
    assert f"Recorded host key {KEY} for vast:9 at proxy:100 (first)." in done.stdout
    assert slot_file(this.root).read_text() == PRESENTED


def test_a_renamed_instance_is_warned_of_before_the_question(tmp_path: Path) -> None:
    this = bare(tmp_path)
    renamed = ok(
        '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
        '"label": "renamed"}}'
    )
    at = pinning(this, tmp_path, Tools("ed25519"), KEY, "", "yes")
    at.wire = ScriptedTransport([renamed, renamed])
    done = at.invoke(record_command, "vast:9")
    assert done.exit_code == 0, done.stderr
    saved = this.held.instance.target.label
    warning = (
        f"Warning: vast:9 was recorded with label {saved}, but is now listed "
        "with label renamed."
    )
    assert warning in done.stderr.splitlines()


def test_the_next_key_type_is_read_when_the_first_is_absent(tmp_path: Path) -> None:
    this, tools = bare(tmp_path), Tools("ecdsa")
    at = pinning(this, tmp_path, tools, KEY, "", "yes")
    assert at.invoke(record_command, "vast:9").exit_code == 0
    assert tools.scans[:2] == ["ed25519", "ecdsa"]


def test_another_key_at_the_endpoint_is_never_pinned(tmp_path: Path) -> None:
    this = bare(tmp_path)
    at = pinning(this, tmp_path, Tools("ed25519", "SHA256:" + "B" * 43), KEY, "", "yes")
    done = at.invoke(record_command, "vast:9")
    assert done.exit_code == 1
    assert "not provably the expected new key" in done.stderr
    assert not slot_file(this.root).exists()


def test_no_terminal_means_no_access_at_all(tmp_path: Path) -> None:
    this = bare(tmp_path)
    at = pinning(this, tmp_path, Tools("ed25519"))
    done = at.invoke(record_command, "vast:9")
    assert done.exit_code == 1
    assert "must be typed at a terminal" in done.stderr
    assert at.entries == []
