#!/usr/bin/env python3
# Check blacklist values, their stored text and an addition which fails.
"""Text from outside is stored fit to show; a failed transaction stores nothing."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, by_program, revision, writing
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist, listed
from compute_ops.core.state.blacklist_types import Machine
from compute_ops.core.state.blacklist_writes import add_to_blacklist

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_outside_words_are_stored_as_one_bounded_printable_line(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    entry = replace(by_program(said="a\nb\0\ud800"), reason="x" * 300)
    with writing(bound) as db:
        [stored] = add_to_blacklist(db, (entry,)).added
    assert stored.report is not None
    assert stored.report.provider_message == "a\\nb\\x00\\ud800"
    assert stored.reason == "x" * 200 + "..."
    with viewed(bound.root) as db:
        assert listed(db, entry.machine) == stored


def test_a_provider_may_have_said_nothing(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    entry = by_program(said="")
    added(bound, entry)
    with viewed(bound.root) as db:
        assert listed(db, entry.machine) == entry


def _add_then_fail(bound: Bound) -> None:
    with writing(bound) as db:
        assert add_to_blacklist(db, (by_operator(),)).added
        message = "failed after the addition"
        raise RuntimeError(message)


def test_a_failure_inside_the_transaction_leaves_no_entry(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    before = revision(bound)
    with pytest.raises(RuntimeError, match="after the addition"):
        _add_then_fail(bound)
    with viewed(bound.root) as db:
        assert blacklist(db) == ()
    assert revision(bound) == before


@pytest.mark.parametrize(
    ("provider", "machine_id", "error"),
    [
        ("", 1, ValueError),
        ("a:b", 1, ValueError),
        ("vast", 0, ValueError),
        ("vast", 1 << 63, ValueError),
        ("vast", True, TypeError),
    ],
)
def test_a_machine_needs_a_provider_and_a_positive_number(
    provider: str, machine_id: int, error: type[Exception]
) -> None:
    with pytest.raises(error):
        Machine(provider, machine_id)
