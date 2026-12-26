#!/usr/bin/env python3
# Imported by the resource command CLI tests: real commands and state.
"""Only the provider wire, credential store, account owner and operator are fakes."""

import io
import json
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING

from cli_resource_action_world import SETTINGS, no_transport, opening
from cli_search_support import READ
from click.testing import CliRunner
from fake_terminal import FakeTerminal

from compute_ops.cli.action_session import ActionHost
from compute_ops.cli.marketplace import Host
from compute_ops.cli.resource_action_host import ResourceHost
from compute_ops.core.command_runner import run_command
from compute_ops.core.confirmation import Confirmation
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import click
    from click.testing import Result

    from compute_ops.core.command_runner import CommandRunner
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.http_transport import HttpTransport


@dataclass
class Desk:
    """One operator machine over a given state area and scripted provider."""

    folder: Path
    root: Path
    wire: HttpTransport
    proof: VerifiedAccount | None
    replies: list[str] = field(default_factory=list)
    run: CommandRunner = run_command
    entries: list[str] = field(default_factory=list)
    prompts: list[str] = field(default_factory=list)
    during: Callable[[], object] | None = None
    sleep: Callable[[float], None] = lambda _: None
    verifier: AccountVerifier | None = None
    terminal: bool = True

    def ask(self, prompt: str) -> str:
        """Act as scripted, then reply; having no reply left is the end of input."""
        self.prompts.append(prompt)
        if self.during is not None:
            self.during()
        if not self.replies:
            raise EOFError
        return self.replies.pop(0)

    def read_key(self, entry: str) -> str:
        """Record the entry asked for and return a harmless key."""
        self.entries.append(entry)
        return "not-a-real-key"

    def host(self) -> ResourceHost:
        """Compose the command's dependencies."""
        verify = self.verifier or (lambda _: self.proof)
        market = Host({}, SetupServices(self.read_key, no_transport, verify))
        stream = FakeTerminal() if self.terminal else io.StringIO()
        said = Confirmation(ask=self.ask, input_stream=stream)
        clock = count(5000).__next__
        session = ActionHost(market, opening(self.wire, verify), said, clock)
        return ResourceHost(session, self.run, self.sleep, self.folder)

    def invoke(
        self,
        build: Callable[[Callable[[], ResourceHost]], click.Command],
        *args: str,
        without: tuple[str, ...] = (),
    ) -> Result:
        """Run one command against a written config file."""
        config = {"state_dir": str(self.root), **READ, **SETTINGS}
        for name in without:
            del config[name]
        path = self.folder / "config.yml"
        path.write_text(json.dumps(config), encoding="utf-8")
        command = build(self.host)
        return CliRunner().invoke(command, [*args, "--config-file", str(path)])
