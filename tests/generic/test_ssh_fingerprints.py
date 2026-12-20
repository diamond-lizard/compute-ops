#!/usr/bin/env python3
# Check recorded keys are read back as fingerprints or refused.
"""Tests for reading an instance's recorded keys back as fingerprints."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.ssh_fingerprints import (
    FingerprintError,
    KeygenReader,
    fingerprints_in,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

ONE = "256 SHA256:abcdef ssh5.vast.ai (ED25519)\n"
TWO = f"{ONE}3072 SHA256:ghijkl ssh5.vast.ai (RSA)\n"


def reading(result: CommandResult, asked: list[list[str]]) -> KeygenReader:
    """Return a reader whose ssh-keygen answers the one scripted result."""

    def run(command: Sequence[str]) -> CommandResult:
        asked.append(list(command))
        return result

    return KeygenReader(run)


def test_a_fingerprint_is_read_out_of_what_ssh_keygen_prints() -> None:
    assert fingerprints_in([ONE.strip()]) == ("SHA256:abcdef",)


def test_the_reader_asks_ssh_keygen_about_exactly_the_given_file() -> None:
    asked: list[list[str]] = []
    reader = reading(CommandResult(0, ONE, ""), asked)
    assert reader(Path("/state/slot")) == ("SHA256:abcdef",)
    assert asked == [["ssh-keygen", "-l", "-f", "/state/slot"]]


def test_several_keys_are_all_reported_for_the_caller_to_refuse() -> None:
    reader = reading(CommandResult(0, TWO, ""), [])
    assert reader(Path("/state/slot")) == ("SHA256:abcdef", "SHA256:ghijkl")


def test_a_failed_ssh_keygen_is_a_refusal_never_an_empty_answer() -> None:
    reader = reading(CommandResult(1, "", "is not a public key file"), [])
    with pytest.raises(FingerprintError, match="is not a public key file"):
        reader(Path("/state/slot"))


def test_output_that_is_not_fingerprints_is_malformed() -> None:
    reader = reading(CommandResult(0, f"{ONE}nothing useful\n", ""), [])
    with pytest.raises(FingerprintError, match="nothing useful"):
        reader(Path("/state/slot"))
