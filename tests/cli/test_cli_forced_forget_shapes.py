#!/usr/bin/env python3
# Check what forget says and leaves for each way the three records can disagree.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import refusal
from cli_forced_forget_damage import all_three, wrong_attempt, wrong_key, wrong_record
from cli_forced_forget_support import force, left, methods, operator, recorded_instance
from cli_resource_action_destroy_support import DESTROY, desk

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

FORCE = "'compute-ops forget --instance vast:{} --force'"
SHAPES = [
    pytest.param(wrong_record, "9", "8", "9", id="wrong record"),
    pytest.param(wrong_record, "8", "8", "9", id="wrong record, its ID"),
    pytest.param(wrong_key, "9", "9", "8", id="wrong key"),
    pytest.param(wrong_key, "8", "9", "8", id="wrong key, its ID"),
    pytest.param(wrong_attempt, "9", "9", "9", id="wrong attempt"),
    pytest.param(wrong_attempt, "8", "9", "9", id="wrong attempt, its ID"),
    pytest.param(all_three, "9", "7", "8", id="all three"),
    pytest.param(all_three, "7", "7", "8", id="all three, record's ID"),
    pytest.param(all_three, "8", "7", "8", id="all three, key's ID"),
]


@pytest.mark.parametrize("unseen", [False, True])
@pytest.mark.parametrize(("breaker", "typed", "record", "key"), SHAPES)
def test_the_records_are_reported_and_only_force_discards_them(  # noqa: PLR0913
    tmp_path: Path,
    breaker: Callable[[Path], None],
    typed: str,
    record: str,
    key: str,
    *,
    unseen: bool,
) -> None:
    place = recorded_instance(tmp_path, unseen=unseen)
    breaker(place.access.root)
    made = left(place.access.root)["attempts"][0][0]
    plain = operator(place, tmp_path)
    said = refusal(plain, forget_command, "--instance", f"vast:{typed}")
    assert f"records of instance vast:{typed} do not fit together" in said
    for found in (f"instance record vast:{record}", f"host-key record vast:{key}"):
        assert found in said
    assert f"rental attempt vast:{made}" in said
    assert FORCE.format(typed) in said
    assert plain.prompts == []
    at = operator(place, tmp_path)
    done = force(at, typed)
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert f"instance record vast:{record}" in done.stdout
    assert f"host-key record of vast:{key}" in done.stdout
    leads = f"vast:{typed} leads to instance record vast:{record}."
    assert (leads in done.stderr) is (typed != record)
    assert left(place.access.root) == {
        "records": [],
        "keys": [(key, "retired")],
        "attempts": [(made, 0 if unseen else 1, "confirmed")],
        "rentals": [("settled",)],
    }
    assert methods(at) == {"GET"}
    again = operator(place, tmp_path)
    assert "no local record" in refusal(
        again, forget_command, "--instance", f"vast:{typed}", "--force"
    )


@pytest.mark.parametrize("breaker", [wrong_record, wrong_key, wrong_attempt])
def test_destroy_instance_keeps_refusing_them(
    tmp_path: Path, breaker: Callable[[Path], None]
) -> None:
    place = recorded_instance(tmp_path)
    breaker(place.access.root)
    at = desk(place, tmp_path)
    at.replies = ["yes"]
    assert "do not fit together" in refusal(at, DESTROY, "vast:9")
    assert at.prompts == []
