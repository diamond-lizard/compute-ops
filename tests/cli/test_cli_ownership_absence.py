#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_ownership_absence.py
"""A foreign account's listings never delete or conclude that anything is gone."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from cli_ownership_support import desk, owned_site, unclear
from destroy_answers import BUSY, EMPTY, GONE, LIVE, deletes
from destroy_ledger import deletions, recorded
from destroy_records import instance
from report_support import tree_state

from compute_ops.cli.resource_action import destroy_command
from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

DESTROY = partial(destroy_command, "instance")


def test_the_same_id_live_under_another_account_is_never_destroyed(
    tmp_path: Path,
) -> None:
    place = owned_site(tmp_path)
    instance(place)
    at, wire = desk(tmp_path, place.access.root, LIVE, LIVE, account=99)
    before = tree_state(place.access.root)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    assert wire.others == []
    assert recorded(place) == (("instance", "9"),)
    assert tree_state(place.access.root) == before


@pytest.mark.parametrize("args", [("--instance", "vast:9"), ("--rental-attempt",)])
def test_a_foreign_empty_inventory_forgets_nothing(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    place = owned_site(tmp_path)
    if args == ("--rental-attempt",):
        args = ("--rental-attempt", unclear(place))
    else:
        instance(place)
    at, wire = desk(tmp_path, place.access.root, EMPTY, EMPTY, account=99)
    at.replies = ["yes"]
    before = tree_state(place.access.root)
    done = at.invoke(forget_command, *args)
    assert done.exit_code == 1
    assert (wire.others, at.prompts) == ([], [])
    assert tree_state(place.access.root) == before


def pending_deletion(folder: Path) -> Site:
    """Record instance 9 and have the provider refuse its delete."""
    place = owned_site(folder)
    instance(place)
    owner, _ = desk(folder, place.access.root, LIVE, LIVE, BUSY)
    assert owner.invoke(DESTROY, "vast:9", "--yes").exit_code == 1
    assert deletions(place) == (("instance", "9", "pending"),)
    return place


def test_a_foreign_empty_inventory_closes_no_pending_deletion(
    tmp_path: Path,
) -> None:
    place = pending_deletion(tmp_path)
    at, wire = desk(tmp_path, place.access.root, GONE, EMPTY, account=99)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    assert "Account binding mismatch" in done.stderr
    assert wire.others == []
    assert deletions(place) == (("instance", "9", "pending"),)


def test_the_bound_account_closes_it_on_the_same_answers(tmp_path: Path) -> None:
    place = pending_deletion(tmp_path)
    at, wire = desk(tmp_path, place.access.root, GONE, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1, done.output
    assert "not listed for this API key" in done.stderr
    assert "pending deletion is now closed" in done.stderr
    assert (len(wire.requests), len(wire.others)) == (6, 2)
    assert wire.others[0].url.endswith("/instances/9/")
    assert deletes(wire.requests) == []
    assert deletions(place) == (("instance", "9", "gone"),)
    assert recorded(place) == (("instance", "9"),)
