#!/usr/bin/env python3
# Imported by the rent-instance CLI tests: the real command over real state.
"""Only the provider wire, credential store, owner, ssh, people and time are fakes."""

import json
from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from cli_rent_config import settings
from cli_rent_wire import RentWire, unused_transport
from click.testing import CliRunner
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import instant_waiting
from vast_rental_adapter_support import Owner, Rig

from compute_ops.api import VastSession
from compute_ops.api_interaction import Confirmation, Terminal, Waiting
from compute_ops.cli.action_session import ActionHost
from compute_ops.cli.marketplace import Host
from compute_ops.cli.rent import rent_instance_command
from compute_ops.cli.rent_host import RentHost
from compute_ops.main import RootGroup
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager
    from pathlib import Path

    from click.testing import Result

    from compute_ops.api import LocalState, RetryConfig
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass
class Machine:
    """One operator machine; ``answer`` None means nobody is at a terminal."""

    folder: Path
    answer: Callable[[str], str] | None = None
    rig: Rig = field(init=False)
    wire: RentWire = field(default_factory=RentWire)
    entries: list[str] = field(default_factory=list)
    prove: Callable[[str], VerifiedAccount | None] | None = None
    instance_creation: bool = True

    def __post_init__(self) -> None:
        """Publish the state area and write the operator's key pair."""
        self.rig = Rig(self.folder / "site", wire=self.wire)
        key = self.folder / "key"
        key.write_text("private", encoding="utf-8")
        key.with_name("key.pub").write_text(self.rig.key, encoding="utf-8")

    def read_key(self, entry: str) -> str:
        """Record the entry asked for and return a harmless key."""
        self.entries.append(entry)
        return "not-a-real-key"

    def session(
        self, key: str, local: LocalState, _retry: RetryConfig
    ) -> AbstractContextManager[VastSession]:
        """Borrow the rig's scripted client under this machine's account proof."""
        prove = self.prove or (lambda _: self.rig.owner.account)
        client, on = self.rig.client, self.instance_creation
        return nullcontext(VastSession(client, lambda _: prove(key), local, on))

    def pace(self, timeout: float, interval: float) -> Waiting:
        """Keep the requested bounds on a clock that only moves when waited on."""
        fake = instant_waiting(self.rig.clock, timeout)
        return Waiting(timeout, interval, fake.progress, fake.clock, fake.sleep)

    def host(self) -> RentHost:
        """Compose the command; only the rental consent is ever answered."""
        stream = None if self.answer is None else FakeTerminal()
        said = Confirmation(ask=self.answer or unexpected_prompt, input_stream=stream)
        other = Terminal(unexpected_prompt, None, FakeTerminal())
        market = Host({}, SetupServices(self.read_key, unused_transport, Owner(None)))
        actions = ActionHost(market, self.session, said, self.rig.access.clock)
        return RentHost(actions, other, other, self.rig.ssh, self.pace)

    def run(self, *args: str, **changed: object) -> Result:
        """Run ``rent-instance`` under the root group's interrupt handling."""
        path = self.folder / "config.yml"
        config = settings(self.rig.access.root, self.folder / "key")
        path.write_text(json.dumps({**config, **changed}), encoding="utf-8")
        group = RootGroup({})
        group.add_command(rent_instance_command(self.host))
        words = ["rent-instance", "--config-file", str(path), *args]
        return CliRunner().invoke(group, words)

    def creates(self) -> int:
        """Count the paid create requests sent."""
        return len(self.rig.wire.sent("PUT"))

    def untouched(self) -> list[object]:
        """Return every credential read and provider request made."""
        return [*self.entries, *self.rig.wire.requests]
