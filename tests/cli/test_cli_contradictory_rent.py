#!/usr/bin/env python3
# Check rent-instance refuses while saved records contradict each other.
"""Real commands and state; only the wire, the owner and ssh are fakes."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import tables, value
from cli_forced_forget_damage import all_three, wrong_attempt, wrong_key, wrong_record
from cli_forced_forget_support import force
from cli_rent_support import Machine
from cli_resource_action_support import Desk
from destroy_answers import EMPTY
from fake_terminal import unexpected_prompt
from fake_transport import ScriptedTransport

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

SHAPES = [
    pytest.param(wrong_record, ("8", "4242", "4242"), "8", id="wrong record"),
    pytest.param(wrong_key, ("4242", "8", "4242"), "4242", id="wrong key"),
    pytest.param(wrong_attempt, ("4242", "4242", "8"), "4242", id="wrong attempt"),
    pytest.param(all_three, ("7", "8", "4242"), "7", id="all three"),
]


@pytest.mark.parametrize("advance", [(), ("--yes",)], ids=["asked", "yes"])
@pytest.mark.parametrize(("breaker", "natives", "named"), SHAPES)
def test_it_refuses_before_the_question_until_forced(
    tmp_path: Path,
    breaker: Callable[[Path], None],
    natives: tuple[str, str, str],
    named: str,
    advance: tuple[str, ...],
) -> None:
    machine = Machine(tmp_path, unexpected_prompt)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    root, proof = machine.rig.access.root, machine.rig.owner.account
    label = value(root, "SELECT label FROM attempt")
    breaker(root)
    before = tables(root)
    refused = machine.run("vast:77", *advance)
    assert refused.exit_code == 1, (refused.stderr, refused.exception)
    record, key, made = natives
    force_text = f"'compute-ops forget --instance vast:{named} --force'"
    for part in (
        f"instance record vast:{record} (label {label})",
        f"host-key record vast:{key}",
        f"rental attempt vast:{made} (label {label})",
        force_text,
        "Nothing is rented while these records remain.",
    ):
        assert part in refused.stderr
    assert (machine.creates(), tables(root)) == (1, before)
    machine.wire.record = None
    wire = ScriptedTransport([EMPTY, EMPTY])
    forced = force(Desk(tmp_path, root, wire, proof, ["yes"]), named)
    assert forced.exit_code == 0, (forced.stderr, forced.exception)
    rented = machine.run("vast:77", "--yes")
    assert rented.exit_code == 0, (rented.stderr, rented.exception)
    assert machine.creates() == 2
