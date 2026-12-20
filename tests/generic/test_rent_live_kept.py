#!/usr/bin/env python3
# Check an offer changed around a fresh volume's creation is refused safely.
"""Before the volume exists nothing is kept; afterwards the volume is named."""

from typing import TYPE_CHECKING

import pytest
from fake_rental import CAPACITY, CREATED, LISTED, MADE, offer_answer
from fake_transport import ok
from refusal_support import refused

from compute_ops.core.offer_changed import OfferChangedError

if TYPE_CHECKING:
    from pathlib import Path


def test_an_offer_changed_during_the_prompt_is_refused_before_any_volume(
    tmp_path: Path,
) -> None:
    answers = [ok(offer_answer()), ok(CAPACITY), ok(offer_answer(dph_total=0.5))]
    transport, clean = refused(
        tmp_path, answers, OfferChangedError, "hourly rate", volume=True
    )
    assert [item.method for item in transport.requests] == ["POST"] * 3
    assert clean


@pytest.mark.parametrize(
    ("changes", "what"),
    [
        ({"dph_total": 0.5}, "hourly rate was accepted"),
        ({"is_bid": True}, "suitability was accepted as suitable"),
        ({"inet_up_cost": 0.002}, "outbound bandwidth was accepted"),
    ],
)
def test_an_offer_changed_after_the_volume_exists_names_the_volume_kept(
    tmp_path: Path, changes: dict[str, object], what: str
) -> None:
    rooms = [ok(CAPACITY), ok(offer_answer()), ok(CAPACITY)]
    made = [ok(offer_answer()), *rooms, ok(MADE), ok(LISTED)]
    answers = [*made, ok(offer_answer(**changes)), ok(CREATED)]
    kept = f"{what}.*Volume .*99 was already created and is kept"
    transport, _ = refused(tmp_path, answers, OfferChangedError, kept, volume=True)
    assert not any(item.url.endswith("/asks/77/") for item in transport.requests)
    assert len(transport.requests) == len(made) + 1
