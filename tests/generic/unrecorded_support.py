#!/usr/bin/env python3
# Name the listed instances that only their tool label knows.
"""Labels carry this tool's prefix and no state in these tests records them."""

from typing import TYPE_CHECKING

from rent_preview_support import preview
from returned_listing_support import showing
from returned_scene_support import scene_for

from compute_ops.core.rent_types import RentResult, Status

if TYPE_CHECKING:
    from destroy_support import Site

STRAY = f"compute_ops_{'ab' * 16}"


def blocked(place: Site, *rows: tuple[str, str | None]) -> str:
    """Require a preview over these rows to stop before any quote; return why."""
    scene = scene_for(place, showing(*rows))
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert scene.market.calls == ["access"]
    return found.detail
