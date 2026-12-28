#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_blacklist_unread.py
"""A blacklist which cannot be read hides nothing, warns and still exits 0."""

import json
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, tampered
from cli_search_support import GPU, READ, World
from older_state_support import mark_older
from restore_preflight_support import active_database
from state_fixtures import bind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from state_fixtures import Bound


def _older(bound: Bound) -> None:
    mark_older(active_database(bound.root))


def _damaged(bound: Bound) -> None:
    tampered(bound.root, "UPDATE blacklist SET added_by = 'someone'")


def _untouched(_: Bound) -> None:
    pass


@pytest.mark.parametrize(
    "case",
    [
        (_older, True, "Older state schema 2;"),
        (_damaged, True, "A machine blacklist entry cannot be read"),
        (_untouched, False, "state_dir: is required"),
    ],
    ids=["older-schema", "damaged-entry", "no-state-dir"],
)
def test_every_offer_is_shown_with_a_warning(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    case: tuple[Callable[[Bound], None], bool, str],
) -> None:
    damage, configured, problem = case
    bound = bind(tmp_path)
    added(bound, by_operator(20))
    damage(bound)
    world = World(tmp_path, capsys, configured=configured)
    args = ({**READ, **GPU}, "--provider", "vast")
    code, text, err = world.run(*args)
    assert code == 0
    assert "vast:77" in text
    assert "hidden" not in text
    code, out, again = world.run(*args, "--json")
    document = json.loads(out)
    found = document["blacklist"]
    assert (code, again) == (0, err)
    assert (found["applied"], found["hidden"]) == (False, 0)
    assert found["problem"].startswith(problem)
    assert [q["blacklist_reason"] for q in document["quotes"]] == [None]
    assert err == (
        f"Warning: the machine blacklist was not applied: {found['problem']}. "
        "Every offer is shown; rent-instance will refuse while the blacklist "
        "cannot be read.\n"
    )
    # A column of dashes would read as "not listed", so none is added.
    assert "Blacklisted" not in text
    assert world.run(*args, "--show-blacklisted") == (0, text, err)
    assert world.run(*args, "--show-blacklisted", "--json") == (0, out, err)
