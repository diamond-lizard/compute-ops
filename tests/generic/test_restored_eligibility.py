#!/usr/bin/env python3
# Check a restored pin's file must still be exactly the saved key around the read.
"""Ineligible restored pins give no commands, and a file swapped mid-read is refused."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import pytest
from checked_support import PIN_LINE, record_fingerprints
from pin_support import slot_file
from restored_support import FAILED, GOOD, VIEW, provider
from retrieval_support import KEY_PATH

from compute_ops.core.reconcile_types import Reconciliation
from compute_ops.providers.vast.report_instance_source import report_run
from compute_ops.providers.vast.restored_status import InstanceUnobservedError
from compute_ops.providers.vast.status_view import status_rows

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

LIVE = Reconciliation(live=(VIEW,))
SWAPPED = "[proxy]:100 ssh-ed25519 second\n"


@dataclass(slots=True)
class SwapAfterRead:
    """Read the fingerprints, then replace the file with another key."""

    target: Path

    def __call__(self, path: Path) -> tuple[str, ...]:
        """Report what the file held, then change what it holds."""
        found = record_fingerprints(path)
        self.target.write_text(SWAPPED)
        return found


def row_of(held: Pinned) -> dict[str, object]:
    """Return the status row, the provider answering one instance read."""
    client, _, verify = provider(GOOD)
    return status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)[0]


def assert_not_restored(held: Pinned) -> None:
    """Assert no restored command, no check, and a failed lookup still raises."""
    row = row_of(held)
    assert row["reach"] is None
    assert "endpoint_check" not in row
    client, _, verify = provider(FAILED)
    with pytest.raises(InstanceUnobservedError):
        status_rows(report_run(client, verify), KEY_PATH, LIVE, held.lookup, 0)


@pytest.mark.parametrize(
    "text",
    [
        SWAPPED,
        PIN_LINE + PIN_LINE,
        "[other]:100 ssh-ed25519 first\n",
        "proxy ssh-ed25519 first\n",
        "@revoked [proxy]:100 ssh-ed25519 first\n",
        "[proxy]:100,[other]:100 ssh-ed25519 first\n",
    ],
)
def test_a_file_that_is_not_the_one_saved_key_gives_no_restored_commands(
    cloned_pin: Pinned, text: str
) -> None:
    held = cloned_pin
    slot_file(held.bound.root).write_text(text)
    assert_not_restored(held)


def test_a_file_swapped_while_the_fingerprint_is_read_gives_no_commands(
    cloned_pin: Pinned,
) -> None:
    held = cloned_pin
    swap = SwapAfterRead(slot_file(held.bound.root))
    assert_not_restored(replace(held, lookup=replace(held.lookup, reader=swap)))
