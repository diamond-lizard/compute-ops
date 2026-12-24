#!/usr/bin/env python3
# Imported by the ownership CLI tests: a desk running the real account verifier.
"""State is bound to account 42; only the wire and the operator are scripted."""

from functools import partial
from typing import TYPE_CHECKING

from cli_resource_action_key_support import KEY, Tools
from cli_resource_action_support import Desk
from destroy_records import fresh_rental, instance
from destroy_support import site_from_bound
from fake_transport import ScriptedTransport
from ownership_wire import BOUND, Owned, verifier
from rental_fixtures import running
from state_fixtures import ScriptedOwner, bind

from compute_ops.cli.resource_action import destroy_command
from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command, record_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from click.testing import Result
    from destroy_support import Site
    from fake_transport import Answer

type Invocation = Callable[[], Result]

OPERATIONS = (
    "destroy-instance",
    "destroy-volume",
    "forget-instance",
    "forget-attempt",
    "adopt",
    "record-host-key",
)


def owned_site(folder: Path) -> Site:
    """Publish state bound to account 42 below ``folder / "site"``."""
    parent = folder / "site"
    parent.mkdir()
    return site_from_bound(bind(parent, ScriptedOwner((BOUND,))))


def desk(
    folder: Path, root: Path, *answers: Answer, account: int = 42
) -> tuple[Desk, Owned]:
    """Return an operator using the real verifier, and the wire it reads."""
    wire = Owned(ScriptedTransport(list(answers)), account)
    return Desk(folder, root, wire, None, verifier=verifier()), wire


def unclear(place: Site) -> str:
    """Leave one unclear rental attempt and return its ID."""
    with running(place.bound) as run:
        run.unclear()
    return run.attempt.attempt_id


def prepare(name: str, at: Desk, place: Site) -> Invocation:
    """Record what the operation needs and return the run of it."""
    if name == "destroy-volume":
        fresh_rental(place)
        return partial(
            at.invoke, partial(destroy_command, "volume"), "vast:11", "--yes"
        )
    if name == "forget-attempt":
        return partial(at.invoke, forget_command, "--rental-attempt", unclear(place))
    if name == "adopt":
        return partial(at.invoke, adopt_command, "--instance", "vast:9")
    instance(place)
    if name == "destroy-instance":
        remove = partial(destroy_command, "instance")
        return partial(at.invoke, remove, "vast:9", "--yes")
    if name == "forget-instance":
        return partial(at.invoke, forget_command, "--instance", "vast:9")
    at.replies, at.run = [KEY, ""], Tools("ed25519")
    return partial(at.invoke, record_command, "vast:9")
