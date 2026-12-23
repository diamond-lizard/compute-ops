#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_report_exits.py
"""A complete inventory exits 0, except that reconcile exits 4 on issues."""

import json
from contextlib import nullcontext
from typing import TYPE_CHECKING

import pytest
from cli_report_support import Machine
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from contextlib import AbstractContextManager
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.cli.report_scope_ports import ScopeHost, ScopeOpener
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.core.reports.inventory_results import Scope

pytest_plugins = ("installed_fixtures",)


def listing(provider: Script) -> ScopeOpener:
    """Open the scripted typed source instead of a provider adapter."""

    def opened(
        _machine: ScopeHost, reads: ProviderReads, *, charges: bool
    ) -> AbstractContextManager[tuple[Scope, ...]]:
        assert (set(reads.access), charges) == ({provider.name}, False)
        return nullcontext((provider.source(),))

    return opened


@pytest.mark.parametrize(
    ("name", "gone", "status"),
    [
        ("status", None, 0),
        ("status", "21", 0),
        ("reconcile", None, 0),
        ("reconcile", "21", 4),
    ],
)
def test_a_complete_inventory_exits_by_command_and_issues(
    name: str, gone: str | None, status: int, installed_site: Site, tmp_path: Path
) -> None:
    bound = installed_site.bound
    if gone:
        adopted(bound, gone, ResourceKind.INSTANCE)
    provider = Script("vast", bound.account, batch(), batch())
    machine = Machine(tmp_path, installed_site.access.root, scopes=listing(provider))
    done = machine.run(name, machine.config(), "--json")
    assert (done.exit_code, done.stderr) == (status, ""), repr(done.exception)
    document = json.loads(done.stdout)
    assert document["provider_errors"] == []
    found = [(item["type"], item["id"]) for item in document["issues"]]
    assert found == ([("unexpected_disappearance", gone)] if gone else [])
    assert provider.calls == ["access", "instances", "volumes"]
