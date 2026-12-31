#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_report_refusals.py
"""Report inputs are validated per flag and a refusal never looks like a report."""

import json
from typing import TYPE_CHECKING

from cli_report_support import Machine

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

pytest_plugins = ("installed_fixtures",)


def machine_at(folder: Path, site: Site) -> Machine:
    return Machine(folder, site.access.root, site.bound.account)


def test_the_billing_window_is_required_only_with_charges(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    config = machine.config(charges_lookback_days="CHANGE_ME")
    ordinary = machine.run("status", config, "--json")
    assert json.loads(ordinary.stdout)["resources"] == []
    machine.entries.clear()
    refused = machine.run("status", config, "--charges")
    assert (refused.exit_code, refused.stdout) == (1, "")
    assert "charges_lookback_days" in refused.stderr
    assert machine.entries == []


def test_reconcile_needs_no_key_setting_and_renders_text(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    config = machine.config()
    del config["ssh_private_key_path"]
    done = machine.run("reconcile", config)
    assert done.exit_code == 0, done.stderr
    assert "Reconcile report" in done.stdout


def test_a_missing_state_area_is_refused_and_not_created(tmp_path: Path) -> None:
    machine = Machine(tmp_path, tmp_path / "absent")
    done = machine.run("status", machine.config())
    assert (done.exit_code, done.stdout) == (1, "")
    assert str(tmp_path / "absent") in done.stderr
    assert not (tmp_path / "absent").exists()


def test_a_malformed_provider_group_is_not_reported_as_an_empty_account(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    done = machine.run("status", machine.config(providers="vast"), "--json")
    assert (done.exit_code, done.stdout) == (1, "")
    assert "providers" in done.stderr


def test_an_emptied_provider_group_still_names_the_recorded_provider(
    installed_site: Site, tmp_path: Path
) -> None:
    machine = machine_at(tmp_path, installed_site)
    done = machine.run("status", machine.config(providers={}), "--json")
    assert done.exit_code == 3
    (problem,) = json.loads(done.stdout)["provider_errors"]
    assert (problem["provider"], problem["reason"]) == ("vast", "unavailable")
    assert machine.entries == []
