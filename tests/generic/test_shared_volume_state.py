#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_shared_volume_state.py
"""Which listed users keep a failed rental's volume, over real state."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from destroy_ledger import deletions
from returned_volume_support import gone_rental, released_rental
from shared_volume_support import port_listing, rented, state_of

from compute_ops.core.rent_preview import Preview

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

WAITING = ("required", "required", "cleanup_volume", "unresolved")
KEPT = ("settled", "settled", "completion", "failed")


@pytest.mark.parametrize(
    ("users", "state", "later"),
    [
        (("88",), WAITING, [("volume", "11")]),
        (("88", "89"), KEPT, []),
    ],
    ids=["may-be-its-own", "one-is-another"],
)
def test_with_its_instance_released_only_two_users_keep_the_volume(
    installed_site: Site,
    users: tuple[str, ...],
    state: tuple[str, ...],
    later: list[tuple[str, str]],
) -> None:
    released_rental(installed_site, FRESH, "11")
    port = port_listing(*users)
    rented(installed_site, port)
    assert port.sends == []
    assert deletions(installed_site) == ()
    assert state_of(installed_site) == state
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
