#!/usr/bin/env python3
# Imported by the tests which change what is proven while a question is open.
"""Each operation is brought to its confirmation, then ``act`` changes the wire."""

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, NamedTuple

from cli_ownership_support import desk, owned_site, unclear
from cli_resource_action_key_support import KEY, Tools
from destroy_answers import EMPTY, LISTED, LIVE
from destroy_records import fresh_rental, instance
from fake_transport import ok
from record_host_key_fixtures import bare
from retrieval_support import INSTANCE_ANSWER
from vast_adoption_support import later_page

from compute_ops.cli.resource_action import destroy_command
from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command, record_command

if TYPE_CHECKING:
    from pathlib import Path

    from cli_resource_action_support import Desk
    from click.testing import Result
    from ownership_wire import Owned

type Act = Callable[[Owned], None]

READS = {
    "destroy-instance": (LIVE,),
    "destroy-volume": (LISTED,),
    "forget-instance": (EMPTY,),
    "forget-attempt": (EMPTY, EMPTY),
    "adopt": tuple(ok(text) for text in later_page()),
    "record-host-key": (ok(INSTANCE_ANSWER),),
}


class Question(NamedTuple):
    """The operator, the wire, the state root and the command to run."""

    at: Desk
    wire: Owned
    root: Path
    run: Callable[[], Result]


def _command(name: str, at: Desk, folder: Path) -> Callable[[], Result]:
    place = owned_site(folder)
    at.root = place.access.root
    if name == "destroy-volume":
        fresh_rental(place)
        return partial(at.invoke, partial(destroy_command, "volume"), "vast:11")
    if name == "forget-attempt":
        return partial(at.invoke, forget_command, "--rental-attempt", unclear(place))
    if name == "adopt":
        return partial(at.invoke, adopt_command, "--instance", "vast:9")
    instance(place)
    if name == "forget-instance":
        return partial(at.invoke, forget_command, "--instance", "vast:9")
    remove = partial(destroy_command, "instance")
    return partial(at.invoke, remove, "vast:9")


def question(name: str, folder: Path, act: Act) -> Question:
    """Prepare ``name`` so that ``act`` happens at its confirmation."""
    record = name == "record-host-key"
    at, wire = desk(folder, folder, *READS[name], account=7 if record else 42)
    run: Callable[[], Result]
    if record:
        at.root = bare(folder).root
        at.replies, at.run = [KEY, "", "yes"], Tools("ed25519")
        run = partial(at.invoke, record_command, "vast:9")
    else:
        at.replies, run = ["yes"], _command(name, at, folder)
    asked = 3 if record else 1

    def during() -> None:
        if len(at.prompts) == asked:
            act(wire)

    at.during = during
    return Question(at, wire, at.root, run)
