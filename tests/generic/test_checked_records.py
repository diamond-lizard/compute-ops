#!/usr/bin/env python3
# Check only the exact saved record is ever handed to ssh, never a weak entry.
"""Markers, wildcards, lists, wrong tokens and other keys are refused."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import provider
from checked_support import PIN_LINE, RecordingRunner, kept_pin
from pin_support import slot_file

from vast_engine.checked_connection import run_checked
from vast_engine.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from pathlib import Path

PIN_RECORDS = [
    "[proxy]:100 ssh-ed25519 second\n",
    PIN_LINE + PIN_LINE,
    "[proxy]:101 ssh-ed25519 first\n",
    "* ssh-ed25519 first\n",
    "proxy,[proxy]:100 ssh-ed25519 first\n",
    "@cert-authority [proxy]:100 ssh-ed25519 first\n",
    "|1|AAAA|AAAA ssh-ed25519 first\n",
    "proxy ssh-ed25519 first\n",
]


@pytest.mark.parametrize("content", PIN_RECORDS)
def test_a_pin_file_that_is_not_the_exact_saved_record_runs_nothing(
    tmp_path: Path, content: str
) -> None:
    held = kept_pin(tmp_path, carried=True)
    slot_file(held.bound.root).write_text(content)
    access, _ = provider(held)
    runner = RecordingRunner()
    with pytest.raises(UnverifiedPinError):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []
    assert slot_file(held.bound.root).read_text() == content
