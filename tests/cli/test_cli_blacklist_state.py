#!/usr/bin/env python3
# Run the blacklist commands against absent and unusable state with make pytest.
"""Absent records are never created, and unusable ones are never called absent."""

import json
import shutil
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from blacklist_support import added, by_operator, revision
from cli_blacklist_support import Operator, outcome
from installation_support import install
from older_state_support import mark_older
from restore_preflight_support import active_database
from state_fixtures import bind

from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import SCHEMA_VERSION

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

ACTIONS = (
    ("add", "--provider", "vast", "7"),
    ("remove", "--provider", "vast", "7"),
    ("list",),
)


@pytest.mark.parametrize("present", [False, True])
def test_without_records_nothing_is_created(tmp_path: Path, *, present: bool) -> None:
    operator = Operator(tmp_path)
    if present:
        operator.state.mkdir(mode=0o700)
    refusal = f"Error: There are no records at {operator.state} yet; "
    refused = (1, "", f"{refusal}nothing was changed\n")
    # add asks about new records, for which this config lacks the provider.
    broken = (1, "", "Error: providers: replace CHANGE_ME\n")
    assert outcome(operator.add("7")) == broken
    assert outcome(operator.remove("7")) == refused
    said = f"There are no records at {operator.state} yet, so none is listed.\n"
    assert outcome(operator.run("list", "--text", "a")) == (0, said, "")
    done = operator.run("list", "--json")
    assert json.loads(done.stdout) == {"records": False, "entries": [], "left_out": 0}
    assert operator.state.exists() == present
    assert not present or list(operator.state.iterdir()) == []


@pytest.mark.parametrize("version", [3, 4, SCHEMA_VERSION - 1, SCHEMA_VERSION + 1])
def test_another_schema_is_refused(tmp_path: Path, version: int) -> None:
    older = f"Error: Older state schema {version};"
    newer = f"Error: Newer state schema {SCHEMA_VERSION + 1} > {SCHEMA_VERSION};"
    said = newer if version > SCHEMA_VERSION else older
    bound = bind(tmp_path)
    database = active_database(bound.root)
    mark_older(database, version)
    before = database.read_bytes()
    for action in ACTIONS:
        done = Operator(tmp_path).run(*action)
        assert (done.exit_code, done.stdout) == (1, "")
        assert done.stderr.startswith(said)
    assert database.read_bytes() == before


def test_a_held_writer_stops_changes_but_not_the_list(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(9))
    before = revision(bound)
    operator = Operator(tmp_path)
    busy = f"State directory {bound.root} is busy; check status or retry later"
    with writer(bound.root):
        assert outcome(operator.add("7")) == (1, "", f"Error: {busy}\n")
        assert outcome(operator.remove("9")) == (1, "", f"Error: {busy}\n")
        assert operator.run("list").exit_code == 0
    assert revision(bound) == before


def _interrupted(root: Path) -> str:
    (root / f"stage-{uuid4().hex}").mkdir(mode=0o700)
    return f"Interrupted publication at {root}; inspect before proceeding"


def _lost(root: Path) -> str:
    shutil.rmtree(root / "active")
    return f"Missing active installation at {root}; check path or restore"


@pytest.mark.parametrize("damage", [_interrupted, _lost])
def test_interrupted_or_lost_state_is_not_called_absent(
    tmp_path: Path, damage: Callable[[Path], str]
) -> None:
    operator = Operator(tmp_path)
    install(operator.state)
    reason = damage(operator.state)
    for action in ACTIONS:
        assert outcome(operator.run(*action)) == (1, "", f"Error: {reason}\n")
