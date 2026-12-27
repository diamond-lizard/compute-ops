#!/usr/bin/env python3
# Check what destroy-instance says when a damaged row stops it after its delete.
"""The delete already agreed still goes out, and its answer is reported."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_sent_support import (
    NAME,
    UNDECODABLE,
    cleanup_pending,
    damage_said,
    destroy,
    refusal_of,
    spoil,
)
from cli_damaged_sent_wire import acknowledging

if TYPE_CHECKING:
    from pathlib import Path

NOTHING = "This run sent no delete."
ACKED = "This run sent a delete, and the provider acknowledged it."
RENTAL = f"the rental of {NAME}"
BAD_ENDPOINT = (
    f"UPDATE readiness SET bootstrap_endpoint = {UNDECODABLE}, "  # noqa: S608
    "bootstrap_started_at = 1"
)


@pytest.mark.parametrize(
    ("sql", "trigger", "fault"),
    [
        ("DELETE FROM readiness", None, "is missing"),
        (BAD_ENDPOINT, "preserve_bootstrap", "cannot be read"),
    ],
)
def test_damaged_readiness_is_named_after_the_delete_went_out(
    tmp_path: Path, sql: str, trigger: str | None, fault: str
) -> None:
    machine = cleanup_pending(tmp_path)
    spoil(machine, sql, trigger)
    provider = acknowledging()
    for sends, said in ((1, ACKED), (0, NOTHING)):
        done, sent = destroy(machine, provider)
        assert sent == sends
        record = f"the readiness of {RENTAL} {fault}"
        assert refusal_of(done) == damage_said(record, said)
        assert "destroy-instance" not in done.stderr


def test_a_missing_rental_is_named_and_the_next_run_closes(tmp_path: Path) -> None:
    machine = cleanup_pending(tmp_path)
    spoil(machine, "DELETE FROM rental")
    provider = acknowledging()
    done, sent = destroy(machine, provider)
    assert sent == 1
    assert refusal_of(done) == damage_said(f"{RENTAL} is missing", ACKED)
    assert "destroy-instance" not in done.stderr
    # Only closing is left, which reads no rental, so this run can finish.
    again, sent = destroy(machine, provider)
    assert (again.exit_code, sent) == (0, 0), again.stderr
    assert "nothing was sent by this run" in again.stdout
