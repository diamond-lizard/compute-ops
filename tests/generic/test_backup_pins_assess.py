#!/usr/bin/env python3
# Check recorded pins against their staged files with make pytest.
"""Missing, mismatched and malformed pins are findings; tool failures abort."""

from typing import TYPE_CHECKING

import pytest
from backup_pins_assess_support import GOOD, ONE, OTHER, assess

if TYPE_CHECKING:
    from pathlib import Path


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
    raise OSError(2, "ssh-keygen is not installed")


def _garbled(_: object) -> tuple[str, ...]:
    raise ValueError


def test_malformed_reader_output_is_a_finding(tmp_path: Path) -> None:
    assert assess(tmp_path, reader=_garbled) == ((ONE, "malformed_file"),)


def test_a_tool_failure_aborts_instead_of_becoming_a_finding(tmp_path: Path) -> None:
    with pytest.raises(OSError, match="not installed"):
        assess(tmp_path, reader=_unreadable)
