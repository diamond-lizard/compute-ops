#!/usr/bin/env python3
# Check a deliberate destroy of an instance whose rental is unfinished and damaged.
"""Recording the removal continues the rental, so its damaged rows stop the run."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_sent_support import (
    NAME,
    UNDECODABLE,
    damage_said,
    destroy,
    refusal_of,
    spoil,
    unfinished_rental,
)
from cli_damaged_sent_wire import acknowledging

if TYPE_CHECKING:
    from pathlib import Path

NOTHING = "This run sent no delete."
ACKED = "This run sent a delete, and the provider acknowledged it."
RENTAL = f"the rental of {NAME}"
# The attachment columns must agree with one another for the row to be stored.
BAD_RENTAL = (
    "UPDATE rental SET attachment = 'existing', mount_path = '/d', "  # noqa: S608
    f"existing_volume_id = {UNDECODABLE}, required_level = 'exact', "
    "mount_timeout_s = 1"
)
BAD_ATTACHED = f"UPDATE instance_terms SET attached_volume_id = {UNDECODABLE}"  # noqa: S608


def test_a_sound_unfinished_rental_does_not_stop_the_destroy(tmp_path: Path) -> None:
    machine = unfinished_rental(tmp_path)
    done, sent = destroy(machine, acknowledging())
    assert (done.exit_code, sent) == (0, 1), done.stderr


@pytest.mark.parametrize(
    ("sql", "trigger", "record"),
    [
        ("DELETE FROM readiness", None, f"the readiness of {RENTAL} is missing"),
        (BAD_RENTAL, "preserve_mount", f"{RENTAL} cannot be read"),
        (
            BAD_ATTACHED,
            "preserve_attachment",
            f"the accepted terms of {RENTAL} cannot be read",
        ),
    ],
)
def test_a_damaged_row_of_an_unfinished_rental_is_named(
    tmp_path: Path, sql: str, trigger: str | None, record: str
) -> None:
    machine = unfinished_rental(tmp_path)
    spoil(machine, sql, trigger)
    provider = acknowledging()
    for sends, said in ((1, ACKED), (0, NOTHING)):
        done, sent = destroy(machine, provider)
        assert sent == sends
        assert refusal_of(done) == damage_said(record, said)
        assert "destroy-instance" not in done.stderr
