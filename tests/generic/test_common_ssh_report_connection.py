"""A host key is recorded for a report only when the ordinary pin proves it."""

import shlex
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from checked_support import PIN_LINE, kept_pin, record_fingerprints
from common_ssh_report_support import ENDPOINT, connection, unrecorded
from pin_support import slot_file
from retrieval_support import KEY_PATH, pinned

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.provider_inventory import SshEndpoint


def test_an_ordinary_pin_gives_strict_options_and_one_reach_command(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=False)
    found = connection(held)
    assert found is not None
    assert found.host_key_recorded
    assert found.known_hosts == slot_file(held.bound.root)
    assert found.record_command is None
    assert found.options is not None
    assert f"UserKnownHostsFile={found.known_hosts}" in found.options
    words = shlex.split(found.reach or "")
    assert words[words.index("-i") + 1] == str(KEY_PATH)
    assert words[-1] == "root@proxy"
    assert (found.kind, found.file_transfer) == (ENDPOINT.kind, True)


@pytest.mark.parametrize(
    "endpoint", [replace(ENDPOINT, host="elsewhere"), replace(ENDPOINT, port=101)]
)
def test_a_changed_endpoint_is_not_the_recorded_one(
    tmp_path: Path, endpoint: SshEndpoint
) -> None:
    held = kept_pin(tmp_path, carried=False)
    unrecorded(connection(held, endpoint))


@pytest.mark.parametrize("stage", ["none", "pending"])
def test_a_missing_or_pending_pin_is_not_recorded(tmp_path: Path, stage: str) -> None:
    unrecorded(connection(pinned(tmp_path, stage)))


def test_a_carried_pin_is_not_shown_as_recorded(tmp_path: Path) -> None:
    unrecorded(connection(kept_pin(tmp_path, carried=True)))


@pytest.mark.parametrize(
    "text",
    [
        "[other]:100 ssh-ed25519 first\n",
        "proxy ssh-ed25519 first\n",
        "[proxy]:101 ssh-ed25519 first\n",
        PIN_LINE + PIN_LINE,
    ],
)
def test_a_file_that_does_not_name_the_endpoint_is_not_recorded(
    tmp_path: Path, text: str
) -> None:
    held = kept_pin(tmp_path, carried=False)
    slot_file(held.bound.root).write_text(text)
    unrecorded(connection(held))


def test_a_file_changed_during_the_proof_is_not_recorded(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    target = slot_file(held.bound.root)

    def swap(path: Path) -> tuple[str, ...]:
        found = record_fingerprints(path)
        target.write_text(PIN_LINE.replace("first", "second"))
        return found

    unrecorded(connection(replace(held, lookup=replace(held.lookup, reader=swap))))


def test_an_unreadable_fingerprint_is_not_recorded(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)

    def broken(path: Path) -> tuple[str, ...]:
        message = f"cannot read {path}"
        raise OSError(message)

    unrecorded(connection(replace(held, lookup=replace(held.lookup, reader=broken))))
