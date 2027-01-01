#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_shared_volume_state.py
"""Which listed users keep a failed rental's volume, over real state."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from destroy_ledger import deletions
from returned_volume_support import gone_rental, released_rental
from shared_volume_support import port_listing, rented, state_of
from state_fixtures import viewed

from compute_ops.core.rent_preview import Preview
from compute_ops.core.state.volume_kept import volumes_kept_for_good
from compute_ops.providers.base.identity import ResourceId

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

WAITING = ("required", "required", "cleanup_volume", "unresolved")
KEPT = ("settled", "retired", "completion", "failed")
OWN = "the label sent"


def _kept(place: Site) -> tuple[ResourceId, ...]:
    with viewed(place.bound.root) as db:
        return volumes_kept_for_good(db)


@pytest.mark.parametrize(
    ("users", "labels", "state", "later"),
    [
        (("88",), {"88": OWN}, WAITING, [("volume", "11")]),
        (("88",), {"88": "another"}, KEPT, []),
        (("88",), {}, KEPT, []),
        (("88", "89"), {"88": OWN}, KEPT, []),
    ],
    ids=["its-own-label", "another-label", "unreadable", "two-users"],
)
def test_with_its_instance_released_only_its_own_label_does_not_keep_the_volume(
    installed_site: Site,
    users: tuple[str, ...],
    labels: dict[str, str],
    state: tuple[str, ...],
    later: list[tuple[str, str]],
) -> None:
    sent = released_rental(installed_site, FRESH, "11")
    port = port_listing(*users)
    port.labels = {k: sent if v == OWN else v for k, v in labels.items()}
    rented(installed_site, port)
    assert port.sends == []
    assert deletions(installed_site) == ()
    assert state_of(installed_site) == state
    volume = (ResourceId("vast", "11"),)
    assert _kept(installed_site) == (volume if state == KEPT else ())
    port.listed = []
    rented(installed_site, port)
    assert port.sends == later


def test_keeping_with_no_instance_left_finishes_the_rental(
    installed_site: Site,
) -> None:
    gone_rental(installed_site, FRESH, "11", "9")
    port = port_listing("88")
    assert isinstance(rented(installed_site, port), Preview)
    assert state_of(installed_site) == KEPT
    port.listed = []
    assert isinstance(rented(installed_site, port), Preview)
    assert port.sends == []
