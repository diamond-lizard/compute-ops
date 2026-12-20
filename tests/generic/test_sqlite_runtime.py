#!/usr/bin/env python3
# Exercise SQLite admission and configuration refusal with make check.
"""Keep unavailable runtimes separate from missing or damaged installations."""

import sqlite3

import pytest

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sqlite_runtime import (
    eligible,
    require_reader_api,
    require_runtime,
)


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


@pytest.mark.parametrize(
    ("option", "binding"),
    [(None, sqlite3.Connection), (0, object)],
)
def test_reader_needs_option_and_configuration_api(
    option: int | None, binding: type[object]
) -> None:
    with pytest.raises(StateError, match="checkpoint-on-close"):
        require_reader_api(option, binding)


@pytest.mark.parametrize("platform", ["darwin", "win32", "freebsd14"])
def test_only_linux_is_supported(platform: str) -> None:
    with pytest.raises(StateError, match=f"only Linux.*{platform}"):
        require_runtime(platform)
