#!/usr/bin/env python3
# Check failed-rental cleanup which settles a never shown instance.
"""A real delivery on real state; readiness and the provider port are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE, UNKNOWN
from key_sight_support import UNSHOWN, sighted_as
from rent_delivery_support import plan_of, ports_of
from rent_lifecycle_support import Fresh, rows
from rental_selection_market_support import USE
from sighting_support import seen_ids, unseen
from test_rent_delivery import go
from test_unseen_cleanup import DISK, MACHINE, Hidden, never_ready
from unseen_deleted_support import NEVER, Blind, failed

from compute_ops.core.destroy_resume_results import Status
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path
    from typing import NoReturn

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.rental_sighting import Sight
    from compute_ops.core.state.deletion_types import Presence
    from compute_ops.core.state.resources import Resource


class Relisted(Hidden):
    """The complete listing shows an instance again just before the volume try."""

    def survey(self, instance: Target | None, label: str) -> Presence:  # noqa: ARG002
        """Show the volume's instance."""
        return LIVE


def test_settled_in_the_cleanup_its_new_volume_is_deleted_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    port = Hidden([ABSENT], [ACK, ACK])
    place = failed(tmp_path, port)
    assert port.sends == [MACHINE, DISK]
    assert unseen(place.access.root) == []
    assert rows(place.bound.root, "SELECT native_id FROM resource") == []
    assert capsys.readouterr().err.count(f"{NEVER}4242") == 1


def test_an_existing_volume_is_not_deleted(tmp_path: Path) -> None:
    port = Hidden([ABSENT], [ACK, ACK])
    place = failed(tmp_path, port, USE)
    assert (port.sends, unseen(place.access.root)) == ([MACHINE], [])


def test_the_volume_is_kept_if_the_instance_is_listed_again(tmp_path: Path) -> None:
    port = Relisted([ABSENT], [ACK, ACK])
    place = failed(tmp_path, port)
    assert (port.sends, unseen(place.access.root)) == ([MACHINE], [])


@pytest.mark.parametrize(
    ("after", "pending"), [(UNKNOWN, ["4242"]), (LIVE, [])], ids=["unread", "listed"]
)
def test_an_unconfirmed_one_keeps_its_volume(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    after: Presence,
    pending: list[str],
) -> None:
    port = Blind([ABSENT], [ACK, ACK], after=after)
    place = failed(tmp_path, port)
    assert (port.sends, unseen(place.access.root)) == ([MACHINE], pending)
    assert seen_ids(place.access.root) == ([] if pending else ["4242"])
    assert place.clock.slept == [30] * 3
    assert NEVER not in capsys.readouterr().err


def test_a_key_which_may_not_see_it_reads_no_further(tmp_path: Path) -> None:
    port = Hidden([ABSENT], [ACK, ACK])
    place = Fresh(parent=tmp_path, port=port)
    give_up = never_ready(sighted=False)

    def target(found: Resource, seen: Sight, extra: object) -> NoReturn:
        place.market.account = sighted_as(place.bound, UNSHOWN)
        give_up(found, seen, extra)

    done = go(place, plan_of(place), replace(ports_of(place), target=target))
    assert port.calls[-1] == ("send", *MACHINE)
    assert unseen(place.access.root) == ["4242"]
    assert done.cleanup is not None
    machine = done.cleanup.results[0]
    assert machine.target.kind is ResourceKind.INSTANCE
    assert machine.status is Status.UNSEEN
