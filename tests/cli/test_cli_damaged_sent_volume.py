#!/usr/bin/env python3
# Check the release advice of an unresolved volume over a damaged record.
"""The command is named only where it could read the attempt."""

from typing import TYPE_CHECKING, cast

import pytest
from cli_damaged_records_support import damaged
from create_attempt_support import failed
from readiness_fakes import VOLUME
from rent_delivery_support import Site, plan_of
from test_rent_delivery import deleter, go

from compute_ops.api_interaction import Terminal
from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rent_stop import settle
from compute_ops.core.rent_types import Askers
from compute_ops.providers.base.provider_failures import FailureCause

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_stop import Arguments

RELEASE = "forget --rental-attempt"


def _unresolved(folder: Path) -> tuple[Site, Delivery]:
    """Return a delivery whose volume create may or may not have landed."""
    site = Site(parent=folder, port=deleter())
    site.volumes = [failed(FailureCause.RATE_LIMIT), VOLUME]
    delivery = go(site, plan_of(site))
    assert delivery.status is Status.UNRESOLVED_VOLUME
    return site, delivery


def _said(site: Site, delivery: Delivery) -> str:
    """Return what the rental says once it stops at this delivery."""
    askers = Askers(Confirmation(), Terminal(), Terminal())
    # A volume left unresolved asks nothing, so no request or ports are read.
    args = cast("Arguments", (site.access, None, None, askers))
    return settle(args, delivery).detail


def test_a_readable_volume_attempt_is_offered_for_release(tmp_path: Path) -> None:
    assert RELEASE in _said(*_unresolved(tmp_path))


def test_a_damaged_volume_price_does_not_withhold_the_release(tmp_path: Path) -> None:
    site, delivery = _unresolved(tmp_path)
    damaged(site.access.root, "UPDATE volume_terms SET price_per_gb_month = 'x'")
    assert RELEASE in _said(site, delivery)


@pytest.mark.parametrize(
    ("spoil", "fault"),
    [
        ("DELETE FROM volume_terms", "Missing accepted terms"),
        ("DELETE FROM attempt", "is missing"),
    ],
)
def test_an_unreadable_volume_attempt_names_the_console(
    tmp_path: Path, spoil: str, fault: str
) -> None:
    site, delivery = _unresolved(tmp_path)
    before = _said(site, delivery)
    damaged(site.access.root, spoil)
    said = _said(site, delivery)
    assert said.startswith(before[: before.index("For the volume creation")])
    assert fault in said
    assert "compute-ops cannot release it because its record is damaged" in said
    assert "Check the Vast console for its volume" in said
    assert RELEASE not in said


def test_a_state_which_cannot_be_opened_is_not_called_damaged(tmp_path: Path) -> None:
    site, delivery = _unresolved(tmp_path)
    (site.access.root / "active").rename(site.access.root / "aside")
    said = _said(site, delivery)
    assert "compute-ops could not read its record" in said
    assert "Check the Vast console for its volume" in said
    assert "damaged" not in said
    assert RELEASE not in said
