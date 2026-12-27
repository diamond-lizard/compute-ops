"""Tests for reading the vast.ai API key out of `pass`."""

from typing import TYPE_CHECKING

import pytest

from compute_ops.core.command_runner import CommandResult, CommandRunner
from compute_ops.core.credential_errors import (
    EmptyEntryError,
    EntryUnreadableError,
    PassUnavailableError,
)
from compute_ops.providers.vast.credentials import read_api_key

if TYPE_CHECKING:
    from collections.abc import Sequence

ENTRY = "vast.ai/api-key"


def answering(result: CommandResult) -> CommandRunner:
    def run(command: Sequence[str]) -> CommandResult:
        assert list(command) == ["pass", "show", ENTRY]
        return result

    return run


def test_the_key_is_the_entry_s_first_line() -> None:
    stored = CommandResult(0, "the-key\nnotes below it\n", "")
    assert read_api_key(ENTRY, answering(stored)) == "the-key"


def test_a_store_that_cannot_produce_the_entry_names_that_entry() -> None:
    refusal = CommandResult(1, "", f"Error: {ENTRY} is not in the password store.")
    with pytest.raises(EntryUnreadableError) as raised:
        read_api_key(ENTRY, answering(refusal))
    assert ENTRY in str(raised.value)
    assert "not in the password store" in str(raised.value)


def test_an_empty_entry_is_refused_rather_than_sent_to_vast_ai() -> None:
    with pytest.raises(EmptyEntryError):
        read_api_key(ENTRY, answering(CommandResult(0, "\n", "")))


def test_a_key_holding_bytes_which_are_not_text_is_never_used() -> None:
    with pytest.raises(EntryUnreadableError, match="not valid text"):
        read_api_key(ENTRY, answering(CommandResult(0, "the-\ufffdkey\n", "")))


def test_a_missing_pass_is_reported_as_the_missing_program_it_is() -> None:
    def missing(command: Sequence[str]) -> CommandResult:
        raise FileNotFoundError(command[0])

    with pytest.raises(PassUnavailableError) as raised:
        read_api_key(ENTRY, missing)
    assert "not installed" in str(raised.value)
