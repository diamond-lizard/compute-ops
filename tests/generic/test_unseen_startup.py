#!/usr/bin/env python3
# Check rentals whose instance is not visible at one or every startup read.
"""Scripted HTTP and fake time around a real rental and its real state."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from sighting_support import seen_ids, unseen
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rent_types import Status as Rented

if TYPE_CHECKING:
    from collections.abc import Container
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

ONE = ("GET", f"/api/v0/instances/{NEW}/")
ALL = ("GET", "/api/v1/instances/")
EMPTY = {"instances": [], "total_instances": 0, "next_token": None}


class Hiding(Wire):
    """Detail reads numbered in ``misses`` omit the instance."""

    def __init__(self, misses: Container[int], *, listed: bool | None) -> None:
        """Say whether a listing shows a missed instance; None: it is unreadable."""
        super().__init__()
        self.misses, self.listed, self.reads = misses, listed, 0

    def send(self, request: HttpRequest) -> HttpResponse:
        """Omit on cue; a delete is acknowledged but the record stays."""
        route = (request.method, urlsplit(request.url).path)
        missed = False
        if route == ONE and self.record:
            self.reads += 1
            missed = self.reads in self.misses
        elif route == ALL and self.record and not self.listed:
            missed = self.reads + 1 in self.misses
        if route == ("DELETE", ONE[1]):
            self.requests.append(request)
            return answer({"success": True})
        if missed:
            self.requests.append(request)
            listing = {} if self.listed is None else EMPTY
            return answer({"instances": None} if route == ONE else listing)
        return super().send(request)


@pytest.mark.parametrize(
    ("misses", "listed"),
    [
        ({1}, False),
        ({1, 2, 3}, False),
        ({2}, True),
        ({3}, True),
        ({2, 3}, True),
        ({2, 3}, None),
    ],
)
def test_a_delayed_or_missed_read_does_not_fail_the_rental(
    tmp_path: Path, misses: set[int], *, listed: bool | None
) -> None:
    rig = Rig(tmp_path, wire=Hiding(misses, listed=listed))
    assert rig.rent().status is Rented.RENTED
    assert seen_ids(rig.access.root) == [str(NEW)]


@pytest.mark.parametrize("read", [2, 3])
def test_a_seen_instance_omitted_by_both_reads_fails(tmp_path: Path, read: int) -> None:
    rig = Rig(tmp_path, wire=Hiding(range(read, 10**6), listed=False))
    done = rig.rent().delivery
    assert done is not None
    assert done.status is Status.FAILED
    assert len(rig.wire.sent("DELETE")) == 1


def test_a_never_shown_instance_blocks_until_a_later_run_sees_it(
    tmp_path: Path,
) -> None:
    wire = Hiding(range(10**6), listed=False)
    rig = Rig(tmp_path, wire=wire)
    assert rig.rent().status is Rented.FOLLOW_UP
    assert (len(wire.sent("DELETE")), unseen(rig.access.root)) == (1, [str(NEW)])
    refused = rig.rent()
    assert refused.status is Rented.BLOCKED
    assert f"instance vast:{NEW}" in refused.detail
    assert "/hour" in refused.detail
    wire.misses, wire.listed = (), True
    first = rig.rent()
    assert first.status is Rented.BLOCKED
    assert "for the first time" in first.detail
    assert (len(wire.sent("PUT")), seen_ids(rig.access.root)) == (1, [str(NEW)])
