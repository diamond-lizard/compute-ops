#!/usr/bin/env python3
# Check a Vast volume's size comes only from its own row, as a whole number or unknown.
"""Anything but a finite positive whole number leaves only that row's size unknown."""

import pytest
from vast_volume_size_support import listed


@pytest.mark.parametrize(
    ("raw", "size"),
    [("53", 53), ("53.0", 53), ("9223372036854775807", (1 << 63) - 1)],
)
def test_a_whole_positive_size_is_read_exactly(raw: str, size: int) -> None:
    assert [info.size_gb for info in listed(raw)] == [size]


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "null",
        "true",
        '"200"',
        "[200]",
        "53.5",
        "1e-1000000",
        "0",
        "-1",
        "9223372036854775808",
        "1e1000000",
    ],
)
def test_an_unusable_size_is_unknown_for_that_row_only(raw: str) -> None:
    assert [info.size_gb for info in listed(raw, "53")] == [None, 53]
