#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_report_states.py
"""An instance in an unlisted state is reported and costs no other row."""

import json
from typing import TYPE_CHECKING

from cli_report_support import Machine
from cli_report_wire import Listings
from resource_fixtures import adopted
from vast_report_support import instance

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

pytest_plugins = ("installed_fixtures",)


def test_status_lists_an_unlisted_state_beside_a_running_instance(
    installed_site: Site, tmp_path: Path
) -> None:
    odd = adopted(installed_site.bound, "21", ResourceKind.INSTANCE)
    usual = adopted(installed_site.bound, "22", ResourceKind.INSTANCE)
    rows = [
        {**instance(21), "label": odd.target.label, "actual_status": "hibernating"},
        {**instance(22), "label": usual.target.label},
    ]
    proof = installed_site.bound.account
    machine = Machine(tmp_path, installed_site.access.root, proof, Listings(rows=rows))
    done = machine.run("status", machine.config(), "--json")
    # Volume listings cannot show absence, so only that inventory is incomplete.
    assert done.exit_code == 3, done.stderr + repr(done.exception)
    document = json.loads(done.stdout)
    seen = [
        (row["id"], row["recorded"], row["state"], row["raw_state"])
        for row in document["resources"]
    ]
    assert sorted(seen) == [
        ("21", True, "unknown", "hibernating"),
        ("22", True, "running", "running"),
    ]
    assert [item["kind"] for item in document["provider_errors"]] == ["volume"]
    assert document["issues"] == []
