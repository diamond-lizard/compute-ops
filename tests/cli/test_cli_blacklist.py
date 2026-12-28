#!/usr/bin/env python3
# Run blacklist add and remove against real disposable state with make pytest.
"""A listed machine keeps its entry; only a listed machine can be removed."""

import json
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, by_program, revision
from cli_blacklist_support import NOW_SHOWN, Operator, outcome
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry


def test_add_stores_an_operator_entry_with_the_clock_time(tmp_path: Path) -> None:
    bind(tmp_path)
    operator = Operator(tmp_path)
    said = "Added vast machine 7 to the blacklist.\nReason: No reason was given\n"
    assert outcome(operator.add("7")) == (0, said, "")
    assert json.loads(operator.run("list", "--json").stdout) == {
        "records": True,
        "entries": [
            {
                "provider": "vast",
                "machine_id": 7,
                "added_at": NOW_SHOWN,
                "added_by": "operator",
                "reason": "No reason was given",
                "instance_id": None,
                "provider_message": None,
            }
        ],
        "left_out": 0,
    }


@pytest.mark.parametrize(
    ("entry", "shown"),
    [
        (by_operator(), "by operator\nReason: slow disk"),
        (by_program(7), "by program\nReason: startup failed"),
    ],
)
def test_a_listed_machine_is_shown_and_left_unchanged(
    tmp_path: Path, entry: BlacklistEntry, shown: str
) -> None:
    bound = bind(tmp_path)
    added(bound, entry)
    before = revision(bound)
    done = Operator(tmp_path).add("7", "--reason", "another")
    said = (
        "vast machine 7 is already on the blacklist; its entry is unchanged.\n"
        f"Added: 1970-01-01T00:00:00+00:00 {shown}\n"
    )
    assert outcome(done) == (0, said, "")
    with viewed(bound.root) as db:
        assert blacklist(db) == (entry,)
    assert revision(bound) == before


def test_a_shortened_reason_is_shown_as_stored(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    done = Operator(tmp_path).add("9223372036854775807", "--reason", "x" * 250)
    stored = "x" * 200 + "..."
    assert done.stdout.endswith(f"\nReason: {stored}\n")
    with viewed(bound.root) as db:
        [entry] = blacklist(db)
    assert (entry.reason, entry.machine.machine_id) == (stored, 2**63 - 1)


def test_remove_takes_either_kind_and_refuses_an_unlisted_one(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7), by_program(8), by_operator(9))
    operator = Operator(tmp_path)
    for number in ("7", "8"):
        said = f"Removed vast machine {number} from the blacklist.\n"
        assert outcome(operator.remove(number)) == (0, said, "")
    before = revision(bound)
    refusal = "Error: vast machine 7 is not on the blacklist; nothing was changed.\n"
    assert outcome(operator.remove("7")) == (1, "", refusal)
    assert revision(bound) == before
    with viewed(bound.root) as db:
        assert blacklist(db) == (by_operator(9),)
