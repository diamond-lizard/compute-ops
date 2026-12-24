#!/usr/bin/env python3
# Check an unreadable volume held by label still needs the charge acknowledgement.
"""Real state and assessment; the provider port is scripted."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from rental_charge_support import assessed, resolving
from returned_volume_support import Surveyed, released_rental
from test_owed_volume_label import VOLUME, acknowledged_late

from compute_ops.core.rental_charge_choice import (
    UnacknowledgedError,
    confirm,
    describe,
)
from compute_ops.core.state.deletion_types import Presence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_an_unreadable_volume_is_shown_and_not_taken_as_acknowledged(
    installed_site: Site,
) -> None:
    released_rental(installed_site, FRESH, "11")
    acknowledged_late(installed_site)
    # Charges are read in order: the instance first, then the volume.
    port = Surveyed([Presence.LIVE, Presence.UNKNOWN])
    found = assessed(installed_site, resolving(installed_site, port))
    seen = {item.fact.key: item.presence for item in found.items}
    assert seen[VOLUME] is Presence.UNKNOWN
    assert "volume vast:11" in describe(found, "compute-ops")
    with pytest.raises(UnacknowledgedError):
        confirm(found, found.scope, None)
    assert port.sends == []
