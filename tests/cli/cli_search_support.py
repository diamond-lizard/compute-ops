#!/usr/bin/env python3
# Imported by the search CLI tests to parse real arguments against fake I/O.
"""Run the real command with a fake credential store and transport."""

import json
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from cli_search_wire import Wire

from compute_ops.cli.marketplace import Host
from compute_ops.cli.search import search_command
from compute_ops.core.clock import utc_microseconds
from compute_ops.providers.vast.account_access import personal_account_verifier
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.credential_errors import CredentialError

ENTRY = "private-reference"
READ: dict[str, object] = {
    "retry": {
        "initial_backoff_seconds": 1,
        "max_backoff_seconds": 1,
        "max_attempts": 1,
    },
    "providers": {"vast": {"api_key_pass_entry": ENTRY}},
}
GPU: dict[str, object] = {"gpu_count": 1, "min_gpu_ram_gb": 12, "disk_gb": 25}


@dataclass
class World:
    """One operator machine: a config folder, ``pass`` and the network."""

    folder: Path
    capsys: pytest.CaptureFixture[str]
    wire: Wire = field(default_factory=Wire)
    key_error: CredentialError | None = None
    entries: list[str] = field(default_factory=list)
    opened: int = 0
    closed: int = 0
    configured: bool = True  # whether the config names ``folder / "state"``

    def read_key(self, entry: str) -> str:
        """Record the entry asked for and return a harmless key."""
        self.entries.append(entry)
        if self.key_error is not None:
            raise self.key_error
        return "not-a-real-key"

    @contextmanager
    def transport(self) -> Iterator[Wire]:
        """Count how often a transport is opened and released."""
        self.opened += 1
        try:
            yield self.wire
        finally:
            self.closed += 1

    def run(
        self, config: dict[str, object] | None, *args: str
    ) -> tuple[object, str, str]:
        """Return the exit code, stdout and stderr; None leaves no config file."""
        path = self.folder / "config.yml"
        if config is not None:
            state = {"state_dir": str(self.folder / "state")}
            named = (state if self.configured else {}) | config
            path.write_text(json.dumps(named), encoding="utf-8")
        verify = personal_account_verifier(utc_microseconds)
        services = SetupServices(self.read_key, self.transport, verify)
        command = search_command(lambda: Host({}, services))
        with pytest.raises(SystemExit) as stop:
            command.main(["--config-file", str(path), *args], prog_name="search")
        captured = self.capsys.readouterr()
        return stop.value.code, captured.out, captured.err
