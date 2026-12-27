#!/usr/bin/env python3
# Check destroy-volume over a damaged record of the rental which made the volume.
"""The volume is named as the target; the delete already agreed still goes out."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged
from cli_resource_action_destroy_support import DESTROY_VOLUME, sent
from cli_resource_action_support import Desk
from destroy_answers import DELETED, EMPTY, LISTED
from destroy_records import fresh_rental
from destroy_support import site
from fake_transport import ScriptedTransport
from resource_fixtures import destroyed, live

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class _Volumes(ScriptedTransport):
    """List the volume and no instance, and accept the delete."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer by route."""
        listed = EMPTY if "/instances/" in request.url else LISTED
        self.answers.append(DELETED if request.method == "DELETE" else listed)
        return super().send(request)


def test_a_recorded_instance_still_keeps_its_volume(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    damaged(place.access.root, "DELETE FROM readiness")
    at = Desk(tmp_path, place.access.root, _Volumes([]), place.bound.account)
    done = at.invoke(DESTROY_VOLUME, "vast:11", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert sent(at) == []
    said = done.stderr[done.stderr.rindex("Error: ") :]
    assert "Confirm removal of the rental instance before its volume" in said
    assert "damaged" not in said
    assert "destroy it there" not in said


def test_a_volume_is_named_over_its_rentals_damaged_record(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    _, machine = fresh_rental(place)
    destroyed(place.bound, live(machine))
    damaged(place.access.root, "DELETE FROM readiness")
    at = Desk(tmp_path, place.access.root, _Volumes([]), place.bound.account)
    done = at.invoke(DESTROY_VOLUME, "vast:11", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert len(sent(at)) == 1
    said = done.stderr[done.stderr.rindex("Error: ") :]
    record = "the readiness of the rental of volume vast:11 is missing"
    assert f"The saved record of {record}. This run sent a delete" in said
    assert "The volume vast:11 may still exist and be billing" in said
    assert "destroy-volume" not in done.stderr
