#!/usr/bin/env python3
# Check a Vast rental logs in as the user its instance record names.
"""Scripted HTTP and fake ssh; rentals and reports judge one record alike."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from test_vast_rental_startup import Loading
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import HOST, NEW, RUNNING

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.instance_observation import instance_info
from compute_ops.providers.vast.instance_target import target_for_record

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

type Fields = dict[str, object]

ACCEPTED: list[tuple[Fields, str]] = [
    ({}, "root"),
    ({"ssh_user": None}, "root"),
    ({"ssh_user": "operator"}, "operator"),
]
REFUSED: list[Fields] = [{"ssh_user": u} for u in ("-oX", "", "Operator", 7)]
UNSPELLABLE: list[Fields] = [{"ssh_user": u} for u in ("a.b", "a" * 33)]
AGREED = [*ACCEPTED, *((case, None) for case in REFUSED + UNSPELLABLE)]


def naming(record: Fields, reported: Fields) -> Fields:
    kept = {name: value for name, value in record.items() if name != "ssh_user"}
    return kept | reported


class Named(Loading):
    """Vast whose new instance names its login user as ``reported``, or not at all."""

    def __init__(self, reported: Fields) -> None:
        """Show the endpoint at once, and keep what the record says of the user."""
        super().__init__(0)
        self.reported = reported

    def made(self, request: HttpRequest) -> HttpResponse:
        """Create as usual, then name the user as scripted."""
        reply = super().made(request)
        self.record = naming(self.record or {}, self.reported)
        return reply


def destination(command: list[str]) -> str:
    index = 1
    while command[index].startswith("-"):
        index += 2
    return command[index]


@pytest.mark.parametrize(("reported", "user"), ACCEPTED)
def test_every_ssh_command_logs_in_as_the_recorded_user(
    tmp_path: Path, reported: Fields, user: str
) -> None:
    rig = Rig(tmp_path, wire=Named(reported))
    done = rig.rent().delivery
    assert done is not None
    sent = {destination(line) for line in rig.ssh.commands if line[0] == "ssh"}
    assert (done.status, sent) == (Status.READY, {f"{user}@{HOST}"})


@pytest.mark.parametrize("reported", REFUSED)
def test_an_unusable_user_sends_no_ssh_and_is_cleaned_up(
    tmp_path: Path, reported: Fields
) -> None:
    wire = Named(reported)
    rig = Rig(tmp_path, wire=wire)
    done = rig.rent().delivery
    assert done is not None
    assert (done.status, rig.ssh.commands) == (Status.FAILED, [])
    assert (len(wire.sent("PUT")), len(wire.sent("DELETE"))) == (1, 1)


def rental_user(record: Fields) -> str | None:
    instance = ResourceId("vast", str(NEW))
    try:
        return target_for_record(Path("/keys/vast"), instance, record).user
    except UnverifiedPinError:
        return None


@pytest.mark.parametrize(("reported", "user"), AGREED)
def test_reports_and_the_rental_agree_on_the_user(
    reported: Fields, user: str | None
) -> None:
    record = naming(RUNNING, reported)
    endpoint = instance_info(record).endpoint
    shown = None if endpoint is None else endpoint.user
    assert (shown, rental_user(record)) == (user, user)
