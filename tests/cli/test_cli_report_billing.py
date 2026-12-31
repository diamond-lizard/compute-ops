#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_report_billing.py
"""Issues reach both reports, and charges are read only when asked for."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_report_support import Machine
from cli_report_wire import Listings
from resource_fixtures import adopted
from vast_report_support import instance

from compute_ops.core.reports.report_types import ISSUES_EXIT
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

pytest_plugins = ("installed_fixtures",)


def machine_at(folder: Path, site: Site, label: str) -> Machine:
    machine = Machine(folder, site.access.root, site.bound.account)
    machine.wire = Listings(rows=[{**instance(21), "label": label}])
    return machine


@pytest.mark.parametrize("name", ["status", "reconcile"])
def test_an_unrecorded_labelled_instance_is_an_issue_with_clean_json(
    name: str, installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site, f"compute_ops_{'0' * 32}")
    done = machine.run(name, machine.config(), "--json")
    expected = 0 if name == "status" else ISSUES_EXIT
    assert done.exit_code == expected, done.stderr + repr(done.exception)
    document = json.loads(done.stdout)
    assert [item["type"] for item in document["issues"]] == ["unrecorded_resource"]
    assert "no local record" in done.stderr


def test_charges_are_read_only_when_asked_for(
    installed_site: Site, tmp_path: Path
) -> None:
    kept = adopted(installed_site.bound, "21", ResourceKind.INSTANCE)
    machine = machine_at(tmp_path, installed_site, kept.target.label)
    ran = machine.run("status", machine.config(), "--json")
    assert ran.exit_code == 0, ran.stderr + repr(ran.exception)
    plain = json.loads(ran.stdout)
    assert [item["state"] for item in plain["billing_coverage"]] == ["not_requested"]
    refused = machine.run("status", machine.config(), "--charges", "--json")
    assert (refused.exit_code, refused.stdout) == (1, ""), repr(refused.exception)
    assert "charges_lookback_days: is required" in refused.stderr
    assert not [r for r in machine.wire.requests if "/charges/" in r.url]
    config = machine.config(charges_lookback_days=30)
    done = machine.run("status", config, "--charges", "--json")
    assert done.exit_code == 3, done.stderr + repr(done.exception)
    (entry,) = json.loads(done.stdout)["billing_coverage"]
    assert (entry["state"], entry["id"]) == ("unavailable", "vast:21")
    assert [r for r in machine.wire.requests if "/charges/" in r.url]


def test_an_empty_ledger_reads_as_none_shown_yet(
    installed_site: Site, tmp_path: Path
) -> None:
    kept = adopted(installed_site.bound, "21", ResourceKind.INSTANCE)
    machine = machine_at(tmp_path, installed_site, kept.target.label)
    config = machine.config(charges_lookback_days=30)
    done = machine.run("status", config, "--charges")
    assert done.exit_code == 3, done.stderr + repr(done.exception)
    note = "None shown yet by the provider (state unavailable); this is not zero."
    assert note in done.stdout.splitlines()
