"""A pin whose file or standing is unsafe never becomes a reach command."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from bootstrap_watch import no_grant_held
from checked_support import PIN_LINE, kept_pin, record_fingerprints
from common_ssh_report_support import connection, info, unrecorded
from pin_support import slot_file
from report_recovery_support import refused
from retrieval_support import KEY_PATH

from compute_ops.core.reports.report_connection import connect
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import observe
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_proving_a_pin_creates_and_changes_no_file(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    before = observe(held.bound.root).inventory.names
    found = connection(held)
    assert found is not None
    assert found.host_key_recorded
    assert observe(held.bound.root).inventory.names == before
    assert slot_file(held.bound.root).read_text() == PIN_LINE


def test_a_file_others_can_read_is_not_recorded(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    slot_file(held.bound.root).chmod(0o644)
    refused(connection(held))


def test_another_key_for_the_same_endpoint_is_not_the_recorded_one(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=False)
    slot_file(held.bound.root).write_text(PIN_LINE.replace("first", "second"))
    refused(connection(held))


@pytest.mark.parametrize(
    "text",
    [
        PIN_LINE + PIN_LINE.replace("first", "second"),
        "@revoked " + PIN_LINE,
        "[proxy]:100,[other]:100 ssh-ed25519 first\n",
    ],
)
def test_a_file_that_is_not_the_one_exact_record_is_not_recorded(
    tmp_path: Path, text: str
) -> None:
    held = kept_pin(tmp_path, carried=False)
    slot_file(held.bound.root).write_text(text)
    refused(connection(held))


def test_an_instance_with_no_record_borrows_no_other_pin(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    other = info(ResourceId(held.identity.provider, "10"))
    found = connect(other, KEY_PATH, held.lookup, DEFAULT_TOOL_IDENTITY)
    unrecorded(found)


def test_no_grant_is_held_while_the_fingerprint_is_read(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    root = held.bound.root

    def exclusive(path: Path) -> tuple[str, ...]:
        with writer(root) as owner:
            no_grant_held(owner)
        return record_fingerprints(path)

    found = connection(replace(held, lookup=replace(held.lookup, reader=exclusive)))
    assert found is not None
    assert found.host_key_recorded
