#!/usr/bin/env python3
# Check settlement and host-key recording refuse damaged links between records.
"""Real commands and damaged rows; only the wire, operator and SSH are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, refusal
from cli_resource_action_key_support import KEY, Tools, pinning
from cli_resource_action_support import Desk
from destroy_answers import EMPTY
from fake_transport import ScriptedTransport
from pin_support import slot_file
from record_host_key_fixtures import bare
from restore_preflight_support import active_database, damage
from settle_attempt_support import pending
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import record_command

if TYPE_CHECKING:
    from pathlib import Path

UNSAVED = "The saved records do not fit together, so this change was not saved"
CHECK = "Check the Vast console for resources that may be billing."


def _settling(folder: Path, sql: str) -> tuple[Desk, str]:
    bound, attempt = pending(folder)
    damaged(bound.root, sql)
    wire = ScriptedTransport([EMPTY, EMPTY, EMPTY, EMPTY])
    at = Desk(folder, bound.root, wire, ACCOUNT, ["yes"])
    return at, attempt.attempt_id


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM operation",
        "UPDATE operation SET op_id = 'x'",
        "UPDATE attempt SET op_id = 'x'",
    ],
)
def test_release_without_its_operation_names_no_command(
    tmp_path: Path, sql: str
) -> None:
    at, attempt = _settling(tmp_path, sql)
    said = refusal(at, forget_command, "--rental-attempt", attempt)
    missing = f"of the operation of rental attempt {attempt} is missing"
    assert f"The saved record {missing}" in said
    assert "forget" not in said
    assert at.prompts == []


def test_release_of_a_foreign_looking_operation_keeps_the_guard_text(
    tmp_path: Path,
) -> None:
    sql = "UPDATE operation SET origin_installation = 'x'"
    at, attempt = _settling(tmp_path, sql)
    said = refusal(at, forget_command, "--rental-attempt", attempt)
    assert f"{UNSAVED} (historical attempt is not dispatchable). {CHECK}" in said
    assert "forget" not in said
    assert "State database operation failed" not in said


@pytest.mark.parametrize(
    ("sql", "trigger"),
    [
        ("UPDATE resource SET slot = 0", None),
        ("UPDATE resource SET slot = 5", None),
        ("DELETE FROM pin_slot", "retain_slot"),
    ],
)
def test_a_key_is_not_asked_for_over_a_slot_not_its_own(
    tmp_path: Path, sql: str, trigger: str | None
) -> None:
    this = bare(tmp_path)
    damage(active_database(this.root), sql, trigger=trigger)
    at = pinning(this, tmp_path, Tools("ed25519"), KEY, "", "yes")
    said = refusal(at, record_command, "vast:9")
    record = "The saved record of instance vast:9 and its host key record"
    assert f"{record} do not fit together" in said
    assert len(at.prompts) == 2
    assert not slot_file(this.root).exists()
