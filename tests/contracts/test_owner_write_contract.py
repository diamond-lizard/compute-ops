#!/usr/bin/env python3
# Refuse forget and volume deletion before reading even a scripted provider.
"""An unavailable owner cannot remove records, pins or provider resources."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_records import pinned_instance
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from forget_support import agreed
from resource_fixtures import adopted
from shown_support import shown
from state_fixtures import ScriptedOwner

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.destroy_flow import destroy_volume_deliberately
from compute_ops.providers.vast.forget_flow import forget_record

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("kind", [ResourceKind.INSTANCE, ResourceKind.VOLUME])
def test_forget_without_owner_evidence_preserves_the_installation(
    tmp_path: Path, kind: ResourceKind
) -> None:
    place = site(tmp_path)
    pinned_instance(place)
    adopted(place.bound, "9", ResourceKind.VOLUME)
    before = observe(place.bound.root, (1,))
    nobody = replace(place.access, verify=ScriptedOwner((None,)))
    transport = ScriptedTransport([])
    with pytest.raises(StateError, match="could not be shown to belong"):
        forget_record(scripted_client(transport), nobody, kind, 9, agreed())
    assert transport.requests == []
    assert observe(place.bound.root, (1,)) == before


def test_volume_destroy_requires_fresh_owner_even_with_a_verified_preview(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    preview = shown(place, ResourceKind.VOLUME, 11)
    before = observe(place.bound.root)
    nobody = replace(place.access, verify=ScriptedOwner((None,)))
    transport = ScriptedTransport([])
    with pytest.raises(StateError, match="could not be shown to belong"):
        destroy_volume_deliberately(
            scripted_client(transport), nobody, 11, preview, place.plan()
        )
    assert transport.requests == []
    assert observe(place.bound.root) == before
