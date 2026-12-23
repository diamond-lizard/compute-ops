#!/usr/bin/env python3
# Imported by the report CLI tests: real commands and state, scripted outside world.
"""Fakes stand in for the outside world; a test may also supply typed scopes."""

import json
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from cli_report_wire import Listings
from cli_search_support import READ
from click.testing import CliRunner

from compute_ops.cli.marketplace import Host
from compute_ops.cli.report import reconcile_command, status_command
from compute_ops.cli.report_host import ReportHost
from compute_ops.cli.report_sources import opened_scopes
from compute_ops.core.command_runner import run_command
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from click.testing import Result
    from ownership_wire import Owned

    from compute_ops.cli.report_scope_ports import ScopeOpener
    from compute_ops.core.credential_errors import CredentialError
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass
class Machine:
    """One operator machine; ``proof`` None vouches for nobody."""

    folder: Path
    root: Path
    proof: VerifiedAccount | None = None
    wire: Listings | Owned = field(default_factory=Listings)
    scopes: ScopeOpener = opened_scopes
    verifier: AccountVerifier | None = None
    key_error: CredentialError | None = None
    transport_error: OSError | None = None
    entries: list[str] = field(default_factory=list)
    closed: int = 0

    def read_key(self, entry: str) -> str:
        """Record the entry asked for and return a harmless key."""
        self.entries.append(entry)
        if self.key_error is not None:
            raise self.key_error
        return "not-a-real-key"

    @contextmanager
    def transport(self) -> Iterator[Listings | Owned]:
        """Fail on request, otherwise count released transports."""
        if self.transport_error is not None:
            raise self.transport_error
        try:
            yield self.wire
        finally:
            self.closed += 1

    def verify(self, _client: VastClient) -> VerifiedAccount | None:
        """Vouch for the account this machine was given."""
        return self.proof

    def host(self) -> ReportHost:
        """Compose the command's dependencies."""
        verify = self.verifier or self.verify
        services = SetupServices(self.read_key, self.transport, verify)
        now = datetime(2026, 1, 1, tzinfo=UTC)
        market = Host({}, services)
        return ReportHost(market, verify, run_command, lambda: now, self.scopes)

    def config(self, **settings: object) -> dict[str, object]:
        """Return usable report settings with the given replacements."""
        base = {"state_dir": str(self.root), "ssh_private_key_path": "/no/key"}
        return {**base, **READ, **settings}

    def run(self, name: str, config: dict[str, object], *args: str) -> Result:
        """Run ``status`` or ``reconcile`` against a written config file."""
        path = self.folder / "config.yml"
        path.write_text(json.dumps(config), encoding="utf-8")
        build = status_command if name == "status" else reconcile_command
        command = build(self.host)
        return CliRunner().invoke(command, ["--config-file", str(path), *args])
