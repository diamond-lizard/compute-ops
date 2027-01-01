#!/usr/bin/env python3
# Forget an instance and a volume which share one native ID.
"""Only the instance's removal clears its host key; absence is scripted."""

from typing import TYPE_CHECKING

import pytest
from destroy_ledger import recorded
from destroy_records import pinned_instance
from pin_support import slot_file
from port_support import forget_absent
from resource_fixtures import adopted

from compute_ops.core.forgetting import NothingRecordedError
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

BOTH = [ResourceKind.INSTANCE, ResourceKind.VOLUME]


@pytest.mark.parametrize("order", [BOTH, BOTH[::-1]], ids=["instance", "volume"])
def test_both_gone_and_only_the_instance_clears_the_key(
    installed_site: Site, order: list[ResourceKind]
) -> None:
    place = installed_site
    machine = pinned_instance(place)
    disk = adopted(place.bound, "9", ResourceKind.VOLUME)
    path = slot_file(place.bound.root)
    key = path.read_bytes()
    lines = {
        ResourceKind.INSTANCE: [
            f"instance record '{machine.target.label}'",
            "host-key record",
        ],
        ResourceKind.VOLUME: [f"volume record '{disk.target.label}'"],
    }
    first, second = order
    assert forget_absent(place, first, "9") == lines[first]
    assert recorded(place) == ((second.value, "9"),)
    if first is ResourceKind.VOLUME:
        assert path.read_bytes() == key
    else:
        assert not path.exists()
    assert forget_absent(place, second, "9") == lines[second]
    assert recorded(place) == ()
    assert not path.exists()


def test_the_other_kind_under_the_same_id_is_not_taken_for_the_instance(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "9", ResourceKind.VOLUME)
    with pytest.raises(NothingRecordedError):
        forget_absent(place, ResourceKind.INSTANCE, "9")
    assert recorded(place) == (("volume", "9"),)
