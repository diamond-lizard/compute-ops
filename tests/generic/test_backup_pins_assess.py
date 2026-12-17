#!/usr/bin/env python3
# Check recorded pins against their staged files with make pytest.
"""Missing, mismatched, unreadable and malformed pins are findings, not errors."""

from typing import TYPE_CHECKING

import pytest
from backup_pins_assess_support import GOOD, ONE, OTHER, assess

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.pin_files import Reader


def test_a_consistent_pin_has_no_finding(tmp_path: Path) -> None:
    assert assess(tmp_path) == ()


@pytest.mark.parametrize(
    ("key", "kind"),
    [
        (None, "missing_file"),
        (b"", "missing_file"),
        (OTHER, "fingerprint_mismatch"),
        (b"junk\n", "malformed_file"),
        (GOOD * 2, "malformed_file"),
    ],
)
def test_a_recorded_key_against_its_file(
    tmp_path: Path, key: bytes | None, kind: str
) -> None:
    assert assess(tmp_path, key) == ((ONE, kind),)


def _unreadable(_: object) -> tuple[str, ...]:
    raise OSError(5, "unreadable")


def _garbled(_: object) -> tuple[str, ...]:
    raise ValueError


@pytest.mark.parametrize(
    ("reader", "kind"),
    [(_unreadable, "unreadable_file"), (_garbled, "malformed_file")],
)
def test_reader_failures_are_findings(
    tmp_path: Path, reader: Reader, kind: str
) -> None:
    assert assess(tmp_path, reader=reader) == ((ONE, kind),)
