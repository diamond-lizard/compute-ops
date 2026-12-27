#!/usr/bin/env python3
# Check what destroy-instance says when a damaged row stops it before any delete.
"""It names the record and what was sent, and never offers the command again."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_sent_support import (
    NAME,
    PENDING_OPERATION,
    UNDECODABLE,
    cleanup_pending,
    damage_said,
    destroy,
    destroy_pending,
    refusal_of,
    spoil,
)
from cli_damaged_sent_wire import acknowledging

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from cli_rent_support import Machine

NOTHING = "This run sent no delete."
OPERATION = f"the operation of the pending delete of {NAME}"
BOTH = (cleanup_pending, destroy_pending)
GONE_ROW = f"DELETE FROM operation {PENDING_OPERATION}"  # noqa: S608
BAD_ORIGIN = (
    f"UPDATE operation SET origin_installation = {UNDECODABLE} "  # noqa: S608
    f"{PENDING_OPERATION}"
)
ENDED = (
    "UPDATE operation SET disposition = 'successful', ended_at = 1 "  # noqa: S608
    f"{PENDING_OPERATION}"
)


@pytest.mark.parametrize("build", BOTH)
@pytest.mark.parametrize(
    ("sql", "fault"),
    [
        (GONE_ROW, "is missing"),
        (BAD_ORIGIN, "cannot be read"),
        (ENDED, "does not fit it"),
    ],
)
def test_a_damaged_operation_stops_before_any_delete(
    tmp_path: Path, build: Callable[[Path], Machine], sql: str, fault: str
) -> None:
    machine = build(tmp_path)
    spoil(machine, sql)
    provider = acknowledging()
    for _ in range(2):
        done, sent = destroy(machine, provider)
        assert sent == 0
        assert refusal_of(done) == damage_said(f"{OPERATION} {fault}", NOTHING)
        assert "destroy-instance" not in done.stderr


def test_a_contradictory_rental_stops_before_any_delete(tmp_path: Path) -> None:
    machine = cleanup_pending(tmp_path)
    spoil(machine, "UPDATE rental SET cleanup_policy = 'settled'")
    provider = acknowledging()
    for _ in range(2):
        done, sent = destroy(machine, provider)
        assert sent == 0
        record = f"the rental of {NAME} does not fit its pending delete"
        assert refusal_of(done) == damage_said(record, NOTHING)
        assert "destroy-instance" not in done.stderr
