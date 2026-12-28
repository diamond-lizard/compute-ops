#!/usr/bin/env python3
# Imported by the tests of a blacklist add which finds no records.
"""Run the real command on the resource commands' scripted operator machine."""

from typing import TYPE_CHECKING, Final

from cli_blacklist_support import NOW
from cli_resource_action_support import Desk
from fake_transport import ScriptedTransport
from state_support import ACCOUNT

from compute_ops.cli.blacklist import blacklist_command
from compute_ops.cli.blacklist_host import Host

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import click
    from click.testing import Result

    from compute_ops.cli.resource_action_host import ResourceHost
    from compute_ops.providers.base.verified_account import VerifiedAccount

QUESTION: Final = "No records were found"
ADDED: Final = "Added vast machine 7 to the blacklist.\nReason: No reason was given\n"


def desk(
    folder: Path,
    *replies: str,
    root: Path | None = None,
    proof: VerifiedAccount | None = ACCOUNT,
) -> Desk:
    """Return a machine which answers ``replies`` over the given state path."""
    place = folder / "state" if root is None else root
    return Desk(folder, place, ScriptedTransport([]), proof, list(replies))


def command_on(machine: Callable[[], ResourceHost]) -> click.Command:
    """Build the blacklist commands over the machine's session services."""
    return blacklist_command(lambda: Host({}, lambda: NOW, machine().session))


def add(operator: Desk, *args: str, numbers: str = "7") -> Result:
    """Add Vast machine 7, or the machines named."""
    return operator.invoke(command_on, "add", "--provider", "vast", *args, numbers)


def refused_add(operator: Desk) -> str:
    """Add, require a refusal which published nothing, and return what it said."""
    done = add(operator)
    assert (done.exit_code, done.stdout) == (1, ""), done.stderr
    assert isinstance(done.exception, SystemExit)
    assert not (operator.root / "active").exists()
    assert not (operator.root / "publication.v1").exists()
    return done.stderr
