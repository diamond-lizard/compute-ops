#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_volume_checks.py
"""rent-instance names the level it achieved and fails each unproven attachment."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from cli_rent_volume_support import ONE, Elsewhere, listing, machine_for
from test_cli_rent_admission import MOUNT
from vast_volume_readiness_support import GuestSsh

if TYPE_CHECKING:
    from pathlib import Path

ARGS = ("vast:77", "--volume", "vast:9", *MOUNT, "--yes")


def test_the_achieved_level_is_disclosed_then_reported(tmp_path: Path) -> None:
    machine, root = machine_for(tmp_path)
    done = machine.run(*ARGS, state_dir=root)
    assert done.exit_code == 0, done.stderr
    assert "exact identity, matched to the volume ID" in done.stderr
    assert "ready; mount evidence: exact" in done.stdout


@pytest.mark.parametrize(
    ("users", "guest", "said"),
    [
        ([5], None, "also listed as used by vast:5"),
        ([], None, "AttachmentNotVerifiedError"),
        (None, (GuestSsh, "/volumes/V.8/_data"), "AttachmentRejectedError"),
        (None, (Elsewhere, "/volumes/V.9/_data"), "AttachmentNotVerifiedError"),
    ],
    ids=["other-instance", "not-attached", "other-volume", "not-mounted"],
)
def test_an_unproven_attachment_fails_the_rental_and_keeps_the_volume(
    tmp_path: Path,
    users: list[int] | None,
    guest: tuple[type[GuestSsh], str] | None,
    said: str,
) -> None:
    machine, root = machine_for(tmp_path)
    if users is not None:
        listing(machine, users)
    if guest is not None:
        kind, source = guest
        ssh = kind()
        ssh.root = source
        machine.rig.ssh = ssh
    done = machine.run(*ARGS, state_dir=root)
    assert done.exit_code == 1, done.stderr
    assert said in done.stderr
    assert done.stdout == ""
    assert [urlsplit(r.url).path for r in machine.wire.sent("DELETE")] == [ONE]


def test_a_timed_out_mount_names_its_stage_volume_path_and_limit(
    tmp_path: Path,
) -> None:
    machine, root = machine_for(tmp_path)
    listing(machine, [])
    done = machine.run(*ARGS, state_dir=root)
    assert done.exit_code == 1, done.stderr
    assert [urlsplit(r.url).path for r in machine.wire.sent("DELETE")] == [ONE]
    assert (
        "AttachmentNotVerifiedError: the instance did not become ready; volume mount "
        "stage timed out: no verified attachment of vast:9 at /data on vast:4242 "
        "within 120s"
    ) in done.stderr
