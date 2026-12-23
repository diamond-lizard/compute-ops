#!/usr/bin/env python3
# Check forget and adopt refuse a volume the account cannot settle.
"""Vast volume listings prove neither absence nor a unique name."""

from typing import TYPE_CHECKING

import pytest
from adoption_support import LABEL
from cli_resource_action_destroy_support import desk
from destroy_answers import LISTED, UNLISTED
from destroy_ledger import recorded
from fake_transport import ScriptedTransport, ok
from resource_fixtures import adopted
from vast_adoption_support import volumes

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from cli_resource_action_support import Desk
    from destroy_support import Site
    from fake_transport import Answer


def methods(at: Desk) -> list[str]:
    assert isinstance(at.wire, ScriptedTransport)
    return [request.method for request in at.wire.requests]


@pytest.mark.parametrize(
    ("listing", "refusal"),
    [
        (LISTED, "still lists volume vast:11"),
        (UNLISTED, "could not establish whether volume vast:11"),
    ],
    ids=["listed", "unlisted"],
)
def test_forgetting_a_volume_keeps_the_record(
    installed_site: Site, tmp_path: Path, listing: Answer, refusal: str
) -> None:
    adopted(installed_site.bound, "11", ResourceKind.VOLUME)
    at = desk(installed_site, tmp_path, listing)
    at.replies = ["yes"]
    done = at.invoke(forget_command, "--volume", "vast:11")
    assert done.exit_code == 1
    assert refusal in done.stderr
    assert at.prompts == []
    assert methods(at) == ["GET"]
    assert recorded(installed_site) == (("volume", "11"),)


def test_adopting_a_volume_refuses_an_unverifiable_name(
    installed_site: Site, tmp_path: Path
) -> None:
    disk = ok(volumes([{"id": 11, "name": LABEL, "status": "active"}]))
    at = desk(installed_site, tmp_path, disk, disk)
    at.replies = ["yes"]
    done = at.invoke(adopt_command, "--volume", "vast:11")
    assert done.exit_code == 1
    assert "Cannot rule out duplicates" in done.stderr
    assert at.prompts == []
    assert methods(at) == ["GET", "GET"]
    assert recorded(installed_site) == ()
