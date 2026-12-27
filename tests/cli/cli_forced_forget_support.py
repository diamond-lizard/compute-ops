#!/usr/bin/env python3
# Imported by the forced forget CLI tests: the operator and what is left.
"""Real commands run over real state; only the wire and operator are fakes."""

from typing import TYPE_CHECKING

from cli_damaged_identity_support import label_of
from cli_resource_action_destroy_support import desk
from destroy_answers import EMPTY
from destroy_records import instance
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from state_fixtures import viewed
from vast_adoption_support import listing, row

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

    from cli_resource_action_support import Desk
    from click.testing import Result
    from destroy_support import Site
    from fake_transport import Answer

    from compute_ops.providers.vast.http_types import HttpRequest

UNREADABLE = ok("{}")


def recorded_instance(folder: Path, *, unseen: bool = False) -> Site:
    """Record rental instance 9 in a fresh site below ``folder``."""
    place = site(folder / "s")
    instance(place, unseen=unseen)
    return place


def listed(native: int, label: str) -> Answer:
    """Return one complete listing showing a single instance."""
    return ok(listing([row(native, label)], 1))


def operator(place: Site, folder: Path, *answers: Answer, reply: str = "yes") -> Desk:
    """Return an operator whose account lists nothing unless told otherwise."""
    at = desk(place, folder, *(answers or (EMPTY, EMPTY)))
    at.replies = [reply]
    return at


def force(at: Desk, native: str = "9") -> Result:
    """Run ``forget --instance --force``."""
    return at.invoke(forget_command, "--instance", f"vast:{native}", "--force")


def left(root: Path) -> dict[str, list[tuple[object, ...]]]:
    """Return what forgetting an instance can change."""
    queries = {
        "records": "SELECT kind, native_id FROM resource ORDER BY kind, native_id",
        "keys": "SELECT instance_id, state FROM pin_slot ORDER BY slot",
        "attempts": (
            "SELECT result_id, gone_at IS NOT NULL, status FROM attempt "
            "WHERE kind = 'instance'"
        ),
        "rentals": "SELECT cleanup_policy FROM rental",
    }
    with viewed(root) as db:
        return {
            name: [tuple(found) for found in db.execute(sql)]
            for name, sql in queries.items()
        }


def requests(at: Desk) -> list[HttpRequest]:
    """Return every request this operator's wire saw."""
    assert isinstance(at.wire, ScriptedTransport)
    return at.wire.requests


def methods(at: Desk) -> set[str]:
    """Return the methods of every request this operator's wire saw."""
    return {request.method for request in requests(at)}


def label(place: Site) -> str:
    """Return the label of the recorded rental attempt."""
    return label_of(place)
