#!/usr/bin/env python3
# Build restored and ordinary pins plus fake provider and ssh runner for checked use.
"""Real state, real files and scripted provider answers; no ssh is ever started."""

import stat
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING

from pin_support import slot_file
from retrieval_support import Pinned, pinned
from state_fixtures import ScriptedOwner, committed

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

ACCOUNT = VerifiedAccount("vast", "7", 1_700_000_000_000_000)
OTHER_INSTALLATION = "0123456789ab4def8123456789abcdef"
PIN_LINE = "[proxy]:100 ssh-ed25519 first\n"
COPY_READ = 2


def record_fingerprints(path: Path) -> tuple[str, ...]:
    """Behave like ssh-keygen on one-record files: one fingerprint per line."""
    lines = path.read_text().splitlines()
    return tuple(f"SHA256:{line.split()[2]}" for line in lines if line.strip())


def kept_pin(
    parent: Path, *, carried: bool, account: VerifiedAccount = ACCOUNT
) -> Pinned:
    """Pin instance 9 for an account (7 unless given) in the real file format."""
    held = pinned(parent, verify=ScriptedOwner((account,)))
    slot_file(held.bound.root).write_text(PIN_LINE)
    if carried:
        with writer(held.bound.root) as owner, committed(owner, account) as db:
            db.execute(
                "UPDATE host_key SET recorded_installation = ?", (OTHER_INSTALLATION,)
            )
    return replace(held, lookup=replace(held.lookup, reader=record_fingerprints))


@dataclass(slots=True)
class RecordingRunner:
    """Record each command and what the private known-hosts file held then."""

    commands: list[list[str]] = field(default_factory=list)
    records: list[str] = field(default_factory=list)
    modes: list[int] = field(default_factory=list)
    paths: list[Path] = field(default_factory=list)

    def __call__(self, command: Sequence[str]) -> CommandResult:
        """Capture the command and the file ssh would have been given."""
        self.commands.append(list(command))
        name = next(x for x in command if x.startswith("UserKnownHostsFile="))
        path = Path(name.partition("=")[2])
        self.paths.append(path)
        self.records.append(path.read_text())
        self.modes.append(stat.S_IMODE(path.stat().st_mode))
        return CommandResult(0, "done", "")


@dataclass(slots=True)
class DuringCopyRead:
    """A reader that lets something happen while the private copy is read."""

    action: Callable[[], None]
    calls: int = field(default=0, init=False)

    def __call__(self, path: Path) -> tuple[str, ...]:
        """Run the action on the second read, which is the private copy's."""
        self.calls += 1
        if self.calls == COPY_READ:
            self.action()
        return record_fingerprints(path)
