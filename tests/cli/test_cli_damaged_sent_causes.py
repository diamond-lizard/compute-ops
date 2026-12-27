#!/usr/bin/env python3
# Check that another cause keeps its own words though a record is also damaged.
"""A later run which the damage really stops then says so."""

import fcntl
from typing import TYPE_CHECKING

from cli_damaged_records_support import value
from cli_damaged_sent_support import (
    NAME,
    cleanup_pending,
    destroy,
    refusal_of,
    spoil,
)
from cli_damaged_sent_wire import Provider, acknowledging
from fake_transport import ScriptedTransport, ok
from restore_preflight_support import active_database
from test_cli_damaged_identity_pending import PRESENT

if TYPE_CHECKING:
    from pathlib import Path


def test_a_busy_operation_lock_is_not_called_damage(tmp_path: Path) -> None:
    machine = cleanup_pending(tmp_path)
    spoil(machine, "DELETE FROM readiness")
    root = machine.rig.access.root
    op_id = value(root, "SELECT op_id FROM deletion")
    lock = active_database(root).parent / "operations" / f"{op_id}.lock"
    with lock.open("rb") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done, sent = destroy(machine, acknowledging())
    said = refusal_of(done)
    assert sent == 0
    assert f"Operation lock is busy: {op_id}.lock" in said
    assert "damaged" not in said


def test_an_unreadable_provider_is_named_before_damage(tmp_path: Path) -> None:
    machine = cleanup_pending(tmp_path)
    spoil(machine, "DELETE FROM readiness")
    other = ok('{"instances": {"id": 1}}')
    done, sent = destroy(machine, ScriptedTransport([PRESENT, other]))
    said = refusal_of(done)
    assert sent == 0
    assert f"could not establish whether {NAME} is on the account" in said
    assert "damaged" not in said


def test_a_still_listed_delete_is_named_before_damage(tmp_path: Path) -> None:
    machine = cleanup_pending(tmp_path)
    spoil(machine, "DELETE FROM readiness")
    provider = Provider(ok('{"success": true}'), removes=False)
    done, sent = destroy(machine, provider)
    said = refusal_of(done)
    assert sent == 1
    assert f"the deletion of {NAME} was acknowledged, but it is still listed" in said
    assert "damaged" not in said
