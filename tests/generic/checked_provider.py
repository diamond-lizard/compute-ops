#!/usr/bin/env python3
# Script the provider side of a checked connection: the instance and the account.
"""The verifier receives the very client that reads the instance."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from checked_support import ACCOUNT
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from retrieval_support import INSTANCE_ANSWER, Pinned, config

from vast_engine.checked_connection import CheckedAccess
from vast_engine.state.bindings import VerifiedAccount

if TYPE_CHECKING:
    from vast_engine.vast_client import VastClient

STALE = VerifiedAccount("vast", "stale", 1)


@dataclass(slots=True)
class ScriptedVerifier:
    """Answer with a fixed proof, or None, and remember each client it was given."""

    proof: VerifiedAccount | None = ACCOUNT
    clients: list[VastClient] = field(default_factory=list)

    def __call__(self, client: VastClient) -> VerifiedAccount | None:
        """Record the client and return the scripted proof."""
        self.clients.append(client)
        return self.proof


def provider(
    held: Pinned,
    instance: str = INSTANCE_ANSWER,
    verifier: ScriptedVerifier | None = None,
) -> tuple[CheckedAccess, ScriptedTransport]:
    """Return checked access answering one instance read, with a stale stored proof."""
    transport = ScriptedTransport([ok(instance)])
    pins = replace(held.lookup, proof=STALE)
    workspace = held.bound.root.parent / "work"
    workspace.mkdir(mode=0o700, exist_ok=True)
    key = config().ssh_private_key_path
    verify = ScriptedVerifier() if verifier is None else verifier
    access = CheckedAccess(scripted_client(transport), verify, pins, workspace, key)
    return access, transport


def instance_at(host: str, port: int, number: int = 9) -> str:
    """Spell a provider answer for the instance at another endpoint."""
    body = f'{{"id": {number}, "ssh_host": "{host}", "ssh_port": {port}}}'
    return f'{{"instances": {body}}}'
