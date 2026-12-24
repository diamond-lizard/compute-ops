#!/usr/bin/env python3
# Check destruction order and that reused storage is never touched, with make pytest.
"""An instance goes before its fresh volume; a reused volume is never destroyed."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LISTED, LIVE, deletes
from destroy_ledger import deletions, recorded
from destroy_records import fresh_rental, reused_rental
from destroy_support import destroy_instance, destroy_volume
from fake_transport import ScriptedTransport

from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_a_fresh_volume_waits_for_its_instance(installed_site: Site) -> None:
    place = installed_site
    fresh_rental(place)
    early = ScriptedTransport([LISTED, DELETED])
    with pytest.raises(StateError, match="before its volume"):
        destroy_volume(place, early)
    assert deletes(early.requests) == []
    assert deletions(place) == ()
    # The volume waits for a listing without its instance, before and after asking.
    answers = [LIVE, DELETED, EMPTY, EMPTY, LISTED, EMPTY, DELETED]
    sent = ScriptedTransport(answers)
    destroy_instance(place, sent)
    destroy_volume(place, sent)
    assert deletes(sent.requests) == ["/api/v0/instances/9/", "/api/v0/volumes/"]
    assert recorded(place) == ()


def test_destroying_an_instance_never_touches_the_volume_it_reused(
    installed_site: Site,
) -> None:
    place = installed_site
    reused_rental(place)
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance(place, transport)
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    assert recorded(place) == (("volume", "11"),)
    assert deletions(place) == (("instance", "9", "deleted"),)
