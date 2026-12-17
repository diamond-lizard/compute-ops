#!/usr/bin/env python3
# Exercise installation database grant scopes.
"""A write grant belongs to one path, one handle and one lifetime."""

import sqlite3
from copy import copy
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from state_support import ACCOUNT

from vast_engine.state.database import change, snapshot
from vast_engine.state.installation import Installation, installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_database_grant_is_exact_and_expires_before_switch(tmp_path: Path) -> None:
    first = install(tmp_path)
    with (
        installation(tmp_path) as reader,
        snapshot(reader) as db,
        pytest.raises(StateError, match="Writer required"),
    ):
        reader.require_writer(reader.path)
    with writer(tmp_path) as owner:
        with installation(tmp_path, owner) as tree:
            path = tree.path
            _check_scope(tree)
        with (
            installation_guard(tmp_path, exclusive=owner),
            pytest.raises(sqlite3.ProgrammingError, match="closed"),
        ):
            db.execute("SELECT 1")
        with (
            pytest.raises(StateError, match="Expired"),
            change(path, tree, first, ACCOUNT),
        ):
            pytest.fail("expired grant allowed a write")


def _check_scope(tree: Installation) -> None:
    """Neither a different name nor a copy is a valid writer grant."""
    path = tree.path
    with pytest.raises(StateError, match="exact"):
        tree.require_writer(path.with_name("other"))
    with pytest.raises(StateError, match="copied"):
        copy(tree).require_writer(path)
