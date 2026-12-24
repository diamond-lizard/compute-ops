#!/usr/bin/env python3
# Check that resumed and explicit volume deletes keep a listed instance's volume.
"""A real failed rental, a scripted port and a recorded or refused deletion."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from destroy_resume_support import resume, strand
from port_support import at
from returned_volume_support import (
    Surveyed,
    charged,
    gone_rental,
    released_rental,
)
from shown_support import shown

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.volume_instance import VolumeKeptError
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

VOLUME = ResourceKind.VOLUME


@pytest.mark.parametrize("seen", [Presence.LIVE, Presence.UNKNOWN])
def test_a_resumed_volume_delete_keeps_a_listed_instances_volume(
    installed_site: Site, seen: Presence
) -> None:
    gone_rental(installed_site, FRESH, "11", "9")
    strand(installed_site, at("11", VOLUME), record=False)
    spent = charged(installed_site)
    port = Surveyed([Presence.LIVE], shows={"9": [seen]})
    (done,) = resume(installed_site, port)
    assert done.status is Status.BLOCKED
    assert "instance vast:9" in done.detail
    assert (port.sends, charged(installed_site)) == ([], spent)


def test_a_resumed_delete_keeps_a_released_instances_volume(
    installed_site: Site,
) -> None:
    label = released_rental(installed_site, FRESH, "11")
    strand(installed_site, at("11", VOLUME), record=False)
    port = Surveyed([Presence.LIVE], shows={"": [Presence.LIVE]})
    (done,) = resume(installed_site, port)
    assert done.status is Status.BLOCKED
    assert (port.surveys, port.sends) == ([("", label)], [])


def test_a_kept_volume_does_not_stop_the_next_resumed_delete(
    installed_site: Site,
) -> None:
    gone_rental(installed_site, FRESH, "11", "9")
    strand(installed_site, at("11", VOLUME), record=False)
    strand(installed_site, at("12", VOLUME))
    port = Surveyed(
        [Presence.LIVE], [Sent(Reply.DELETED)], shows={"9": [Presence.LIVE]}
    )
    kept, done = resume(installed_site, port)
    assert (kept.status, done.status) == (Status.BLOCKED, Status.DELETED)
    assert port.sends == [("volume", "12")]


@pytest.mark.parametrize(
    ("answers", "asked"),
    [([Presence.LIVE], False), ([Presence.ABSENT, Presence.LIVE], True)],
    ids=["before-the-question", "under-the-lock"],
)
def test_an_explicit_volume_destroy_is_refused_and_records_nothing(
    installed_site: Site, answers: list[Presence], *, asked: bool
) -> None:
    place = installed_site
    gone_rental(place, FRESH, "11", "9")
    port = Surveyed([Presence.LIVE], shows={"9": list(answers)})
    output = io.StringIO()
    said = Confirmation(given_in_advance=True, output=output)
    plan = replace(place.plan(), confirmation=said)
    preview = shown(place, VOLUME, 11)
    with pytest.raises(VolumeKeptError, match="instance vast:9"):
        destroy(port, place.access, at("11", VOLUME), preview, plan)
    assert bool(output.getvalue()) is asked
    assert (port.sends, charged(place)) == ([], [])
