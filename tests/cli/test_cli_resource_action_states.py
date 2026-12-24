#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_resource_action_states.py
"""The reported state neither blocks destroying nor lets a listed record go."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_resource_action_destroy_support import DESTROY, desk, sent
from cli_resource_action_support import Desk
from destroy_answers import DELETED, EMPTY
from destroy_ledger import recorded
from destroy_records import instance
from fake_transport import ScriptedTransport, ok

from compute_ops.cli.resource_action_forget import forget_command

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

STATES = pytest.mark.parametrize(
    "state",
    [{"actual_status": "hibernating"}, {"actual_status": None}, {}],
    ids=["unlisted", "null", "missing"],
)


@STATES
def test_an_instance_is_destroyed_once_agreed_whatever_its_state(
    state: dict[str, object], installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    row = {"id": 9, "ssh_host": "proxy", "ssh_port": 100, **state}
    live = ok(json.dumps({"instances": row}))
    at = desk(installed_site, tmp_path, live, live, DELETED, EMPTY)
    at.replies = ["yes"]
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 0, done.stderr
    assert len(at.prompts) == 1
    assert sent(at) == ["/api/v0/instances/9/"]
    assert recorded(installed_site) == ()


@STATES
def test_a_listed_instance_is_not_forgotten_whatever_its_state(
    state: dict[str, object], installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    rows = [{"id": 9, "label": "x", **state}]
    body = {"instances": rows, "total_instances": 1, "next_token": None}
    wire = ScriptedTransport([ok(json.dumps(body))])
    proof = installed_site.bound.account
    at = Desk(tmp_path, installed_site.access.root, wire, proof, ["yes"])
    done = at.invoke(forget_command, "--instance", "vast:9")
    assert done.exit_code == 1
    assert "still lists" in done.stderr
    assert at.prompts == []
    assert recorded(installed_site) == (("instance", "9"),)
