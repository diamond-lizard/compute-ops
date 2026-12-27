#!/usr/bin/env python3
# Stand in for ssh and ssh-keygen against real known-hosts files in a test.
"""Appends the presented key under accept-new, and refuses anything else."""

import os
from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.core.command_runner import CommandResult

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

KEY_PREFIX = "key "
# The launch checks made before any spend; they touch no instance and no file.
PROBES = (("ssh", "-V"), ("ssh-keygen", "-l", "-f", os.devnull))


def option(command: Sequence[str], name: str) -> str:
    """Return the value of one ``-o name=value`` option of an ssh command."""
    prefix = f"{name}="
    return next(
        item.removeprefix(prefix) for item in command if item.startswith(prefix)
    )


def keys_in(path: Path) -> list[str]:
    """Return the fingerprints of the key lines a known-hosts file holds."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    keys = (line for line in lines if line.startswith(KEY_PREFIX))
    return [line.removeprefix(KEY_PREFIX) for line in keys]


class FakeOpenSsh:
    """A command runner behaving as an instance presenting one host key."""

    def __init__(
        self,
        key: str = "SHA256:first",
        during: Callable[[], None] = lambda: None,
    ) -> None:
        """Present ``key``; run ``during`` inside every ssh and ssh-keygen call."""
        self.key = key
        self.during = during
        self.up = True
        self.keygen_fails = False
        self.commands: list[list[str]] = []
        self.probes: list[str] = []
        self.missing: set[str] = set()

    def __call__(self, command: Sequence[str]) -> CommandResult:
        """Answer one ssh or ssh-keygen command; a launch check is kept apart."""
        if command[0] in self.missing:
            raise FileNotFoundError(2, "No such file or directory", command[0])
        if tuple(command) in PROBES:
            self.probes.append(command[0])
            return CommandResult(0, "", "")
        self.commands.append(list(command))
        self.during()
        if command[0] == "ssh-keygen":
            return self.keygen(Path(command[-1]))
        return self.ssh(command)

    def keygen(self, path: Path) -> CommandResult:
        """Print one fingerprint line per key line, as ssh-keygen -l would."""
        if self.keygen_fails:
            return CommandResult(1, "", "is not a public key file")
        shown = "".join(f"256 {item} host (ED25519)\n" for item in keys_in(path))
        return CommandResult(0, shown, "")

    def ssh(self, command: Sequence[str]) -> CommandResult:
        """Connect, adding the key to an empty file only under accept-new."""
        if not self.up:
            return CommandResult(255, "", "ssh: connect to host: Connection refused")
        path = Path(option(command, "UserKnownHostsFile"))
        known = keys_in(path)
        if not known and option(command, "StrictHostKeyChecking") != "accept-new":
            return CommandResult(255, "", "Host key verification failed.")
        if not known:
            self.remember(path)
        elif self.key not in known:
            said = "WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!"
            return CommandResult(255, "", said)
        return CommandResult(0, "", "")

    def remember(self, path: Path) -> None:
        """Append the presented key to the known-hosts file, as accept-new does."""
        with path.open("a", encoding="utf-8") as stream:
            stream.write(f"{KEY_PREFIX}{self.key}\n")
