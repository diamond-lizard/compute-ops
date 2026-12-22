#!/usr/bin/env python3
# Imported by the restore-state command tests, which run with make pytest.
"""Real commands, state and storage; the wire, owner, key and person are fakes."""

import io
import json
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from cli_search_support import READ
from click.testing import CliRunner
from fake_client import scripted_client
from fake_terminal import FakeTerminal
from installation_support import install
from library_api_support import Listings
from pin_support import fingerprints
from restore_install_script import clock

from compute_ops.api import VastSession
from compute_ops.cli.restore import restore_state_command
from compute_ops.cli.restore_host import RestoreHost
from compute_ops.core.confirmation import Confirmation
from compute_ops.core.credential_errors import EmptyEntryError
from compute_ops.maintenance import backup_state

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from click.testing import Result

    from compute_ops.api import LocalState, OwnerProof, RetryConfig
    from compute_ops.providers.base.verified_account import VerifiedAccount


def plain_backup(folder: Path) -> Path:
    """Back up a bound installation holding nothing at risk."""
    install(folder / "source")
    return backup_state(folder / "source", fingerprints).path


@dataclass
class Machine:
    """One operator machine around the state area ``folder / "state"``."""

    folder: Path
    proof: VerifiedAccount | None = None
    reply: str = "yes"
    terminal: bool = True
    key_missing: bool = False
    asked: int = 0
    now: Callable[[], int] = field(default_factory=clock)

    @property
    def root(self) -> Path:
        """Name the state directory the config points at."""
        return self.folder / "state"

    def read_key(self, entry: str) -> str:
        """Return a harmless key, or fail as an empty entry does."""
        if self.key_missing:
            raise EmptyEntryError(entry)
        return "not-a-real-key"

    @contextmanager
    def session(
        self, key: str, verify: OwnerProof, local: LocalState, _retry: RetryConfig
    ) -> Iterator[VastSession]:
        """Open a session over an empty account."""
        client = scripted_client(Listings())
        yield VastSession(client, lambda _: verify(key), local)

    def answer(self, _prompt: str) -> str:
        """Count the question and give the scripted reply."""
        self.asked += 1
        return self.reply

    def host(self) -> RestoreHost:
        """Compose the command's dependencies."""
        stream = FakeTerminal() if self.terminal else io.StringIO()
        return RestoreHost(
            env={},
            read_key=self.read_key,
            open_session=self.session,
            verify=lambda _: self.proof,
            confirmation=Confirmation(ask=self.answer, input_stream=stream),
            pins=fingerprints,
            clock=self.now,
        )

    def run(self, *args: str) -> Result:
        """Run restore-state against a written config file."""
        path = self.folder / "config.yml"
        config = {"state_dir": str(self.root), **READ}
        path.write_text(json.dumps(config), encoding="utf-8")
        command = restore_state_command(self.host)
        return CliRunner().invoke(command, ["--config-file", str(path), *args])
