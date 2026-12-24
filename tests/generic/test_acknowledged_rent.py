#!/usr/bin/env python3
# Check the rent runs after a failed rental's instance is confirmed late.
"""One refuses and the next deletes the volume, on real state, with make pytest."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE, Listings
from port_script_support import Unlisted
from readiness_fakes import World
from rent_lifecycle_support import Fresh, Voices, rent_at, rows

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_mount_identity import IdentityResult

if TYPE_CHECKING:
    from pathlib import Path


def test_the_first_run_refuses_and_the_next_deletes_the_volume(
    tmp_path: Path,
) -> None:
    kept = Unlisted(lingers=True)
    port = Listings([LIVE], [ACK, ACK], gone=kept, listings=[LIVE])
    world = World(identity=IdentityResult.MISMATCH)
    site = Fresh(parent=tmp_path, port=port, world=world)
    first = rent_at(site, Voices(site.bound.root))
    assert "is kept" in first.detail
    assert [kind for kind, _ in port.sends] == ["instance"]
    port.listings = [ABSENT]
    with pytest.raises(StateError, match="run the rental again"):
        rent_at(site, Voices(site.bound.root))
    assert [kind for kind, _ in port.sends] == ["instance"]
    declined = Voices(site.bound.root, {"consent": "no"})
    rent_at(site, declined, advance=False)
    assert [kind for kind, _ in port.sends] == ["instance", "volume"]
    assert rows(site.bound.root, "SELECT native_id FROM resource") == []
