#!/usr/bin/env python3
# Check destruction order and that reused storage is never touched, with make pytest.
"""An instance goes before its fresh volume; a reused volume is never destroyed."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, LISTED, LIVE, deletes
from destroy_ledger import deletions, recorded
from destroy_records import fresh_rental, reused_rental
from destroy_support import destroy_instance, destroy_volume, site
from fake_transport import ScriptedTransport

from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_fresh_volume_waits_for_its_instance(tmp_path: Path) -> None:
    place = site(tmp_path)
    fresh_rental(place)
    early = ScriptedTransport([LISTED, DELETED])
    with pytest.raises(StateError, match="before its volume"):
        destroy_volume(place, early)
    assert deletes(early.requests) == []
    assert deletions(place) == ()
    sent = ScriptedTransport([LIVE, DELETED, LISTED, DELETED])
    destroy_instance(place, sent)
    destroy_volume(place, sent)
    assert deletes(sent.requests) == ["/api/v0/instances/9/", "/api/v0/volumes/"]
    assert recorded(place) == ()


def test_destroying_an_instance_never_touches_the_volume_it_reused(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    reused_rental(place)
    transport = ScriptedTransport([LIVE, DELETED])
    destroy_instance(place, transport)
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    assert recorded(place) == (("volume", "11"),)
    assert deletions(place) == (("instance", "9", "deleted"),)
