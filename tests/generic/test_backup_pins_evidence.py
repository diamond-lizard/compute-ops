#!/usr/bin/env python3
# Check unrecorded, pending and bootstrap-contradicted pins with make pytest.
"""A pending write masks the file checks; bootstrap claims bind bootstrap keys only."""

from typing import TYPE_CHECKING

import pytest
from backup_pins_assess_support import (
    ELSEWHERE,
    GOOD,
    NEW,
    ONE,
    OTHER,
    TWO,
    assess,
    edit,
)
from backup_pins_support import put

if TYPE_CHECKING:
    from pathlib import Path

ENDPOINT = "UPDATE host_key SET endpoint = ?"
PRINT = "UPDATE host_key SET fingerprint = ?"
SOURCE = "UPDATE host_key SET source = 'independent', endpoint = ?"


@pytest.mark.parametrize(
    ("data", "kinds"),
    [
        (GOOD, ["unrecorded_file"]),
        (b"", []),
        (b"junk\n", ["malformed_file", "unrecorded_file"]),
    ],
)
def test_a_file_without_any_record(
    tmp_path: Path, data: bytes, kinds: list[str]
) -> None:
    found = assess(tmp_path, setup=lambda root: put(root, TWO, data))
    assert found == tuple((TWO, kind) for kind in kinds)


@pytest.mark.parametrize("key", [None, GOOD, OTHER])
def test_a_pending_write_is_neither_missing_nor_contradictory(
    tmp_path: Path, key: bytes | None
) -> None:
    assert assess(tmp_path, key, stop="ssh") == ((ONE, "pending_write"),)


@pytest.mark.parametrize(
    ("sql", "arg", "key", "kinds"),
    [
        (ENDPOINT, ELSEWHERE, GOOD, ["endpoint_mismatch"]),
        (PRINT, "SHA256:new", NEW, ["fingerprint_mismatch"]),
        (SOURCE, ELSEWHERE, GOOD, []),
    ],
)
def test_bootstrap_records_contradict_only_bootstrap_keys(
    tmp_path: Path, sql: str, arg: str, key: bytes, kinds: list[str]
) -> None:
    def damage(root: Path) -> None:
        edit(root, sql, arg)

    found = assess(tmp_path, key, setup=damage)
    assert found == tuple((ONE, kind) for kind in kinds)
