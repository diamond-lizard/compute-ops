#!/usr/bin/env python3
# Check destroy-instance by ID for a record listed under another label or none.
"""Real commands and state; only the wire and the operator are scripted."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_answers import DELETED, EMPTY
from destroy_ledger import deletions, recorded
from destroy_records import instance
from fake_transport import ok

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


@pytest.mark.parametrize("label", ["someone_else", None], ids=["altered", "unlabelled"])
def test_a_relabelled_record_is_destroyed_by_id_with_one_delete(
    installed_site: Site, tmp_path: Path, label: str | None
) -> None:
    instance(installed_site)
    found = {"id": 9, "label": label, "ssh_host": "proxy", "ssh_port": 100}
    live = ok(json.dumps({"instances": found}))
    at = desk(installed_site, tmp_path, live, live, DELETED, EMPTY)
    at.replies = ["yes"]
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 0, done.stderr
    assert "Destroyed instance vast:9." in done.stdout
    assert len(at.prompts) == 1
    assert sent(at) == ["/api/v0/instances/9/"]
    assert deletions(installed_site) == (("instance", "9", "deleted"),)
    assert recorded(installed_site) == ()
