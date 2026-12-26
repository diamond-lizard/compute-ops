#!/usr/bin/env python3
# Check what destroy-instance says of a never shown instance's volume, and does.
"""Real state, previews and rentals; only the provider's answers are scripted."""

import io
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK
from destroy_answers import EMPTY, GONE, NOW
from destroy_records import fresh_rental, reused_rental
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from key_sight_support import previewed
from port_support import at
from rent_lifecycle_support import Voices, rent_at
from rental_selection_market_support import USE
from test_unseen_cleanup import DISK, MACHINE
from unseen_deleted_support import Blind, failed, unconfirmed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.rent_types import Status
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from pathlib import Path

    from unseen_deleted_support import Record

    from compute_ops.core.rental_selection_types import RentalSelection

FRESH = "volume vast:11, made for it: this command keeps it and it bills"
KEPT = "volume vast:11, kept"


@pytest.mark.parametrize(
    ("record", "said", "unsaid"),
    [(fresh_rental, FRESH, KEPT), (reused_rental, KEPT, "may delete it")],
    ids=["its own", "an existing one"],
)
def test_both_questions_are_truthful_about_the_volume(
    tmp_path: Path, record: Record, said: str, unsaid: str
) -> None:
    place = site(tmp_path / "asked")
    record(place, unseen=True)
    asked = previewed(place.access, GONE).detail
    pending = unconfirmed(tmp_path / "acknowledged", record)
    closing = previewed(pending.access, GONE, EMPTY).detail
    for text in (asked, closing):
        assert said in text
        assert unsaid not in text
        assert "may" in text
        assert "accepted " in text
    assert "has never shown this instance" in closing


@pytest.mark.parametrize(
    ("named", "deleted"), [(None, [DISK]), (USE, [])], ids=["its own", "existing"]
)
def test_the_next_rental_deletes_only_a_new_volume(
    tmp_path: Path, named: RentalSelection | None, deleted: list[tuple[str, str]]
) -> None:
    port = Blind([ABSENT], [ACK, ACK])
    place = failed(tmp_path, port, named)
    port.after = ABSENT
    client = scripted_client(ScriptedTransport([GONE, EMPTY]))
    question = instance_preview_for(client, place.access, 4242, NOW)
    agreed = Confirmation(given_in_advance=True, output=io.StringIO())
    plan = Plan(agreed, DeleteBudget(2, 5), lambda _: None)
    assert destroy(port, place.access, at("4242"), question, plan) is True
    assert port.sends == [MACHINE]
    voices = Voices(place.bound.root, {"consent": "no"})
    assert rent_at(place, voices, advance=False).status is Status.DECLINED
    assert port.sends == [MACHINE, *deleted]
