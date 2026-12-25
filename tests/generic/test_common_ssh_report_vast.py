"""Vast publishes its transport and a lower-case machine block only when exact."""

import shlex
from typing import TYPE_CHECKING

import pytest
from checked_support import kept_pin
from common_ssh_report_support import unrecorded
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from retrieval_support import KEY_PATH, pinned
from vast_report_support import page

from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.instance_observation import instance_info
from compute_ops.providers.vast.report_inventory import report_inventory

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from compute_ops.core.reports.report_connection import ReportConnection

ROW: dict[str, object] = {
    "id": 19,
    "actual_status": "running",
    "ssh_host": "node.example",
    "ssh_port": 2210,
}


def _listed_without_a_user(held: Pinned) -> ReportConnection:
    """Report the held instance from a Vast listing that names no SSH user."""
    listed: dict[str, object] = {
        "id": 9,
        "actual_status": "running",
        "label": held.instance.target.label,
        "ssh_host": "proxy",
        "ssh_port": 100,
    }
    transport = ScriptedTransport([ok(page([listed], 1)), ok('{"volumes": []}')])
    account = held.bound.account
    source = report_inventory(scripted_client(transport), lambda _: account)
    setup = ConnectionSetup(KEY_PATH, held.lookup.reader)
    report = build_report(
        held.bound.root, (source,), DEFAULT_TOOL_IDENTITY, connections=setup
    )
    (row,) = report.resources
    assert row.connection is not None
    return row.connection


def test_a_pinned_instance_listed_without_a_user_is_reached_as_root(
    tmp_path: Path,
) -> None:
    found = _listed_without_a_user(kept_pin(tmp_path, carried=False))
    assert found.destination == "root@proxy"
    assert found.host_key_recorded
    assert shlex.split(found.reach or "")[-1] == "root@proxy"


def test_an_unpinned_instance_listed_without_a_user_gets_the_record_hint(
    tmp_path: Path,
) -> None:
    found = unrecorded(_listed_without_a_user(pinned(tmp_path, "none")))
    assert found.destination == "root@proxy"
    command = DEFAULT_TOOL_IDENTITY.command_name
    assert found.record_command == f"{command} record-host-key vast:9"


def test_a_valid_machine_number_is_published_in_the_vast_block() -> None:
    assert instance_info({**ROW, "machine_id": 7}).extras == {"vast": {"machine_id": 7}}


@pytest.mark.parametrize("machine", [None, 0, -1, True, "7", 7.0])
def test_any_other_machine_value_publishes_nothing(machine: object) -> None:
    assert instance_info({**ROW, "machine_id": machine}).extras == {}
