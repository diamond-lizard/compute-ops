#!/usr/bin/env python3
# Retry a failed rent end to end: earned negative, idle writer, fresh preview.
"""The original advance consent never carries over; a retry asks everything again."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST
from creation_support import status_of
from readiness_fakes import INSTANCE, OTHER, VOLUME
from rent_lifecycle_support import Fresh, Voices, rent_at
from returned_listing_support import Listing, Volumes
from settle_attempt_support import FakeLookup
from test_rent_delivery import deleter

from compute_ops.core.rent_types import Status
from compute_ops.core.retry_quit_choice import Disposition
from compute_ops.core.settlement_session import Session
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

    from rent_delivery_support import Answer

    from compute_ops.core.settlement_session import Resolver


def lost_instance_site(parent: Path) -> Fresh:
    """Fail the first instance create unresolved; a second one would succeed."""
    volumes: list[Answer] = [VOLUME, OTHER]
    instances: list[Answer] = [LOST, INSTANCE]
    return Fresh(parent=parent, port=deleter(), volumes=volumes, instances=instances)


def sessions(site: Fresh) -> Resolver:
    lookup = FakeLookup([CompleteNegative()])
    pair = Session(site.access, lookup, Listing(), Volumes())
    return lambda _: pair


def test_a_retry_asks_again_and_sends_a_separate_attempt(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)
    voices = Voices(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=sessions(site))
    (earlier,) = result.earlier
    assert earlier.outcome is not None
    assert (earlier.status, earlier.outcome.disposition) == (
        Status.FOLLOW_UP,
        Disposition.RETRY,
    )
    assert result.status is Status.RENTED
    assert result.delivery is not None
    assert (result.delivery.instance and result.delivery.instance.target.identity) == (
        INSTANCE
    )
    asked = [item for item in voices.asked if item[0] in ("retry", "consent")]
    assert asked == [("retry", False), ("consent", False)]
    first, second = site.instance_orders
    assert first.attempt.attempt_id != second.attempt.attempt_id
    assert first.attempt.label != second.attempt.label
    made, again = site.volume_orders
    assert made.attempt.attempt_id != again.attempt.attempt_id
    released = status_of(site.bound, first.attempt.attempt_id)
    assert released is AttemptStatus.RELEASED
    assert status_of(site.bound, second.attempt.attempt_id) is AttemptStatus.CONFIRMED
    assert site.port is not None
    assert site.port.sends == [("volume", VOLUME.native_id)]


@pytest.mark.parametrize(
    ("reply", "retries", "status", "left"),
    [
        ("later", 1, Status.FOLLOW_UP, AttemptStatus.UNCLEAR),
        ("retry", 0, Status.RETRY_LIMIT, AttemptStatus.RELEASED),
    ],
)
def test_the_original_yes_never_starts_another_round(
    tmp_path: Path, reply: str, retries: int, status: Status, left: AttemptStatus
) -> None:
    site = lost_instance_site(tmp_path)
    voices = Voices(site.bound.root, {"retry": reply})
    result = rent_at(site, voices, retries=retries, sessions=sessions(site))
    (first,) = site.instance_orders
    assert result.status is status
    assert [who for who, _ in voices.asked if who == "consent"] == []
    assert status_of(site.bound, first.attempt.attempt_id) is left
    assert len(site.volume_orders) == 1
