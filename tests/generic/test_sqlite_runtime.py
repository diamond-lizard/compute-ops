#!/usr/bin/env python3
# Exercise SQLite admission and configuration refusal with make check.
"""Keep unavailable runtimes separate from missing or damaged installations."""

from typing import TYPE_CHECKING

import pytest
from state_support import PrivateWriter

from vast_engine.state.connections import connection
from vast_engine.state.installation_probe import inspect_installation
from vast_engine.state.layout import Status
from vast_engine.state.locks import writer
from vast_engine.state.schema import StateError
from vast_engine.state.sqlite_runtime import admission, eligible

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path


@pytest.mark.parametrize(
    "version",
    [
        (3, 36, 0),
        (3, 37, 0),
        (3, 44, 5),
        (3, 45, 0),
        (3, 46, 1),
        (3, 47, 1),
        (3, 49, 2),
        (3, 50, 6),
        (3, 51, 2),
        (3, 52, 0),
        (3, 52, 1),
        (4, 0, 0),
    ],
)
def test_unqualified_releases(version: tuple[int, ...]) -> None:
    assert not eligible(version)


@pytest.mark.parametrize(
    "version",
    [
        (3, 44, 6),
        (3, 44, 7),
        (3, 50, 7),
        (3, 50, 8),
        (3, 51, 3),
        (3, 53, 0),
        (3, 54, 1),
        (3, 55, 0),
    ],
)
def test_corrected_release_families(version: tuple[int, ...]) -> None:
    assert eligible(version)


def _reject() -> None:
    message = "Unsupported runtime"
    raise StateError(message)


def test_refusal_precedes_first_use(tmp_path: Path) -> None:
    root = tmp_path / "new" / "state"

    def prepare() -> Iterator[None]:
        with writer(root, create=True):
            yield

    guarded = admission(_reject, prepare)
    with pytest.raises(StateError, match="Unsupported"), guarded():
        pytest.fail("granted writer access")
    assert inspect_installation(root).layout.status is Status.ABSENT
    assert not list(tmp_path.iterdir())


def test_refusal_precedes_file_reservation(tmp_path: Path) -> None:
    path = tmp_path / "new.sqlite"

    def reserve() -> Iterator[sqlite3.Connection]:
        with connection(path, PrivateWriter(tmp_path), create=True) as db:
            yield db

    guarded = admission(_reject, reserve)
    with pytest.raises(StateError, match="Unsupported"), guarded():
        pytest.fail("opened database")
    assert not path.exists()
