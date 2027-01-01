#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rental_charge_order.py
"""The charge question says a volume is deleted only after what uses it."""

from typing import TYPE_CHECKING

import rental_charge_support as rc

from compute_ops.core.rental_charge_choice import describe

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

STEP = "    check it, or destroy it deliberately: compute-ops destroy-"


def test_only_the_volume_command_waits_for_its_users(installed_site: Site) -> None:
    said = describe(rc.scene(installed_site), "compute-ops").splitlines()
    assert [line for line in said if line.startswith(STEP)] == [
        f"{STEP}instance vast:9",
        f"{STEP}volume vast:11, only after every instance using it is gone",
    ]
