#!/usr/bin/env python3
# Check instances which a rental's own earlier work settles or first sees.
"""Real interrupted deletions on real state; only the providers are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE
from destroy_records import instance
from destroy_resume_support import KindPort
from destroy_support import site
from port_script_support import Before
from port_support import at
from rent_delivery_support import plan_of, ports_of
from rent_lifecycle_support import Fresh, Voices, rent_at
from rent_preview_support import Scene, preview
from shown_support import shown
from test_rent_delivery import go
from test_unseen_cleanup import DISK, MACHINE, Hidden, never_ready
from unseen_deleted_support import NEVER

from compute_ops.core.destroy_run import destroy
from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import RentResult, Status

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def killed(parent: Path) -> Site:
    """Destroy a never shown instance 9 and die before its delete leaves."""
    place = site(parent)
    instance(place, unseen=True)
    unlisted = replace(shown(place), unlisted=True)
    port = KindPort([ABSENT], [Before(RuntimeError("killed"))])
    with pytest.raises(RuntimeError, match="killed"):
        destroy(port, place.access, at(), unlisted, place.plan())
    return place


def test_settled_by_a_resumed_cleanup_it_stops_no_rental(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    port = Hidden([ABSENT], [Before(KeyboardInterrupt()), ACK, ACK])
    place = Fresh(parent=tmp_path, port=port)
    ports = replace(ports_of(place), target=never_ready(sighted=False))
    with pytest.raises(KeyboardInterrupt):
        go(place, plan_of(place), ports)
    capsys.readouterr()
    voices = Voices(place.bound.root, {"consent": "no"})
    done = rent_at(place, voices, advance=False)
    assert done.status is Status.DECLINED
    assert [who for who, _ in voices.asked] == ["consent"]
    assert port.sends == [MACHINE, DISK]
    assert capsys.readouterr().err.count(f"{NEVER}4242") == 1


def test_settled_by_a_resumed_destroy_it_stops_no_rental(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    place = killed(tmp_path)
    port = KindPort([ABSENT], [ACK])
    found = preview(Scene(place.access, place.bound.account, port=port))
    assert isinstance(found, Preview)
    assert port.sends == [("instance", "9")]
    assert capsys.readouterr().err.count(f"{NEVER}9") == 1


def test_listed_once_by_the_resumed_destroy_it_still_stops(tmp_path: Path) -> None:
    place = killed(tmp_path)
    port = KindPort([ABSENT, ABSENT, LIVE, ABSENT], [ACK])
    found = preview(Scene(place.access, place.bound.account, port=port))
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert "for the first time" in found.detail
