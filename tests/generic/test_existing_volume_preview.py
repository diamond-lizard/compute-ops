#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_existing_volume_preview.py
"""Before consent an existing volume shows what is listed and what was bought."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from rental_selection_market_support import USE, Market, selection_ports
from rental_selection_state_support import installed, tool_volume
from rental_selection_support import mounted, volume
from rental_selection_terms_support import ASK, FakeVolumes
from vast_volume_create_support import FRESH, OWNED, REUSE, rig_of

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_summary import describe
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.provider_inventory import VolumeInfo

BILLS = "This volume already bills for storage; the prices here don't include it."
RATE = "Rate accepted when you bought it:"


def shown(
    access: StateAccess, info: VolumeInfo, asked: RentalSelection = USE
) -> tuple[str, ...]:
    ports = selection_ports(Market(), FakeVolumes(seen=ExactMatch(info)))
    return describe(select_rental(access, ports, asked))


@pytest.mark.parametrize("recorded", [False, True], ids=["no-record", "adopted"])
def test_without_saved_terms_no_rate_is_quoted(
    tmp_path: Path, *, recorded: bool
) -> None:
    access, bound = installed(tmp_path)
    if recorded:
        tool_volume(bound)
    lines = shown(access, volume(size_gb=50))
    assert "Listed by Vast now: size 50 GiB" in lines
    assert BILLS in lines
    assert "vast.status: active" in lines
    assert "Volume vast:9 will be attached" in lines
    assert "Cleanup: never deletes it" in lines
    assert not [line for line in lines if line.startswith(RATE)]


def test_the_rates_accepted_at_purchase_are_shown(tmp_path: Path) -> None:
    rig, wire = rig_of(tmp_path)
    assert rig.rent(FRESH).status is Status.RENTED
    wire.rooms = []  # no current offer can supply a rate
    assert REUSE.policy == mounted(existing=OWNED)
    lines = shown(rig.access, volume(ref=OWNED), replace(ASK, policy=REUSE.policy))
    assert f"{RATE} 0.045 USD/GB-month; 0.008 USD/hour" in lines


@pytest.mark.parametrize(
    ("changes", "line"),
    [
        ({"size_gb": None}, "Listed by Vast now: size not published"),
        ({"state": None}, "vast.status: not published"),
        ({"state": "exited"}, "vast.status: exited"),
        ({"state": "a\nb\x1b"}, "vast.status: a\\nb\\x1b"),
    ],
)
def test_listed_facts_are_shown_and_refuse_nothing(
    tmp_path: Path, changes: dict[str, object], line: str
) -> None:
    access, _ = installed(tmp_path)
    assert line in shown(access, volume(**changes))
