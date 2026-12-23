#!/usr/bin/env python3
# Imported by the host-key CLI tests: scripted SSH tools and a pinning desk.
"""Neither ssh-keyscan nor ssh-keygen runs; the pin files and state are real."""

from typing import TYPE_CHECKING

from cli_resource_action_support import Desk
from fake_transport import ScriptedTransport, ok
from retrieval_support import INSTANCE_ANSWER

from compute_ops.core.command_runner import CommandResult

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from host_key_scene import Scene

KEY = "SHA256:" + "A" * 43
PRESENTED = "[proxy]:100 ssh-ed25519 first\n"


class Tools:
    """An endpoint presenting one key type and a fingerprint reader for it."""

    def __init__(self, key_type: str, fingerprint: str = KEY) -> None:
        """Present ``key_type`` and fingerprint every copy as ``fingerprint``."""
        self.key_type = key_type
        self.fingerprint = fingerprint
        self.scans: list[str] = []

    def __call__(self, command: Sequence[str]) -> CommandResult:
        """Answer ssh-keyscan and ssh-keygen without running either."""
        if command[0] == "ssh-keygen":
            return CommandResult(0, f"256 {self.fingerprint} host (ED25519)\n", "")
        wanted = command[command.index("-t") + 1]
        self.scans.append(wanted)
        return CommandResult(0, PRESENTED if wanted == self.key_type else "", "")


def pinning(this: Scene, folder: Path, tools: Tools, *replies: str) -> Desk:
    """Return an operator for the scene's unpinned instance."""
    wire = ScriptedTransport([ok(INSTANCE_ANSWER), ok(INSTANCE_ANSWER)])
    at = Desk(folder, this.root, wire, this.account, list(replies))
    at.run = tools
    return at
