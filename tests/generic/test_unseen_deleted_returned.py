#!/usr/bin/env python3
# Check an instance settled as never shown which a later listing shows.
"""A real failed rental and two real rent runs; only the providers are scripted."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT
from rent_lifecycle_support import Voices, rent_at, rows
from rent_preview_support import Scene, preview
from returned_listing_support import Listing, showing
from unseen_deleted_support import stuck

from compute_ops.core.rent_types import RentResult, Status

if TYPE_CHECKING:
    from pathlib import Path

LABEL = "SELECT label FROM attempt WHERE kind = 'instance'"


@pytest.mark.parametrize(
    ("native", "renamed", "history"),
    [
        ("4242", None, "it"),
        ("4242", "mine", "it"),
        ("5555", None, "that one"),
    ],
    ids=["same ID", "same ID, other label", "new ID"],
)
def test_listed_later_it_is_named_and_blocks_the_next_rental(
    tmp_path: Path, native: str, renamed: str | None, history: str
) -> None:
    place, port = stuck(tmp_path)
    port.after = ABSENT
    ((label,),) = rows(place.bound.root, LABEL)
    rent_at(place, Voices(place.bound.root, {"consent": "no"}), advance=False)
    scene = Scene(place.access, place.bound.account)
    scene.listing = Listing([showing((native, renamed or str(label)))])
    refused = preview(scene)
    assert isinstance(refused, RentResult)
    assert refused.status is Status.BLOCKED
    assert f"vast:{native}" in refused.detail
    assert f"this state recorded {history} as deleted" in refused.detail
