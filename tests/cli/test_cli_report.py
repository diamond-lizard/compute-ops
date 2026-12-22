#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_report.py
"""A provider that cannot be listed stays visible beside the ones that can."""

import json
from typing import TYPE_CHECKING

from cli_report_support import Machine
from cli_report_wire import Listings
from cli_search_support import ENTRY

from compute_ops.core.credential_errors import EmptyEntryError

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

pytest_plugins = ("installed_fixtures",)


def machine_at(folder: Path, site: Site, *, proven: bool = True) -> Machine:
    proof = site.bound.account if proven else None
    return Machine(folder, site.access.root, proof)


def test_without_owner_proof_nothing_is_listed_and_the_report_is_incomplete(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site, proven=False)
    done = machine.run("status", machine.config(), "--json")
    assert (done.exit_code, done.stderr) == (3, "")
    (problem,) = json.loads(done.stdout)["provider_errors"]
    assert problem["reason"] == "account_unverified"
    assert problem["cause"] == "owner_proof_unavailable"
    assert machine.wire.requests == []
    assert machine.closed == 1


def test_other_resources_are_counted_and_listed_only_with_all(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    machine.wire = Listings(foreign=2)
    counted = json.loads(machine.run("status", machine.config(), "--json").stdout)
    listed = machine.run("status", machine.config(), "--all", "--json")
    (summary,) = counted["other_resources"]
    assert (summary["count"], summary["rows"]) == (2, [])
    assert len(json.loads(listed.stdout)["other_resources"][0]["rows"]) == 2


def test_an_unusable_provider_does_not_hide_the_others(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    machine.wire = Listings(foreign=1)
    providers = {"vast": {"api_key_pass_entry": ENTRY}, "elsewhere": {}}
    done = machine.run("status", machine.config(providers=providers), "--json")
    document = json.loads(done.stdout)
    assert done.exit_code == 3
    assert "providers.elsewhere" in done.stderr
    assert document["other_resources"][0]["count"] == 1
    failed = {item["provider"] for item in document["provider_errors"]}
    assert "elsewhere" in failed


def test_an_unreadable_credential_is_explained_outside_the_json(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    machine.key_error = EmptyEntryError(ENTRY)
    done = machine.run("reconcile", machine.config(), "--json")
    assert done.exit_code == 3
    assert "providers.vast" in done.stderr
    assert ENTRY not in done.stderr + done.stdout
    (problem,) = json.loads(done.stdout)["provider_errors"]
    assert (problem["provider"], problem["cause"]) == ("vast", "auth")


def test_a_connection_that_cannot_open_is_reported_without_its_raw_text(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    machine.transport_error = OSError("raw-detail")
    done = machine.run("status", machine.config(), "--json")
    assert done.exit_code == 3
    assert "could not open a connection" in done.stderr
    assert "raw-detail" not in done.stderr + done.stdout
    (problem,) = json.loads(done.stdout)["provider_errors"]
    assert (problem["provider"], problem["cause"]) == ("vast", "other")
