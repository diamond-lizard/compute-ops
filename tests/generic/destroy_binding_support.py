#!/usr/bin/env python3
# Help destruction tests change the installation under an answered prompt.
"""Real publication, adoption and refusals that must send and record nothing."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import LISTED, LIVE, deletes
from destroy_ledger import deletions
from destroy_recovery_support import asked, restore
from destroy_support import destroy_instance, destroy_volume
from fake_transport import ScriptedTransport
from recovery_site_checks import complete
from resource_fixtures import adopted

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_support import Site

    from compute_ops.core.destroy_preview import DestructionPreview


def other_volume(place: Site) -> None:
    """Move the installation to a new revision without touching instance 9."""
    adopted(place.bound, "77", ResourceKind.VOLUME)


def replaced(place: Site) -> None:
    """Replace the installation by a restored copy, then finish its recovery."""
    restore(place)
    complete(place)


def refused(
    place: Site,
    preview: DestructionPreview,
    match: str,
    during: Callable[[], None] | None = None,
    kind: ResourceKind = ResourceKind.INSTANCE,
) -> None:
    """Destroy instance 9 (or volume 11) expecting a refusal that did nothing."""
    volume = kind is ResourceKind.VOLUME
    transport = ScriptedTransport([LISTED if volume else LIVE])
    destroy = destroy_volume if volume else destroy_instance
    plan = asked(place, during=during)
    with pytest.raises(StateError, match=match):
        destroy(place, transport, plan=plan, preview=preview)
    assert deletes(transport.requests) == []
    assert deletions(place) == ()
