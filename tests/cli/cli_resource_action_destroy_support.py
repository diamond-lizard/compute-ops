#!/usr/bin/env python3
# Imported by the destroy CLI tests: a desk over one installed site.
"""Script the wire and read back which deletions were sent."""

from functools import partial
from typing import TYPE_CHECKING

from cli_resource_action_support import Desk
from destroy_answers import deletes
from fake_transport import ScriptedTransport

from compute_ops.cli.resource_action import destroy_command

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from fake_transport import Answer

DESTROY = partial(destroy_command, "instance")
DESTROY_VOLUME = partial(destroy_command, "volume")


def desk(place: Site, folder: Path, *answers: Answer) -> Desk:
    """Return a proven operator whose wire gives ``answers`` in order."""
    wire = ScriptedTransport(list(answers))
    return Desk(folder, place.access.root, wire, place.bound.account)


def sent(at: Desk) -> list[str]:
    """Return the path of every DELETE this desk sent."""
    assert isinstance(at.wire, ScriptedTransport)
    return deletes(at.wire.requests)
