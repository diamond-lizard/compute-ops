#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_auto_blacklist_late.py
"""A key which arrives after the limit lists the machine, if the quote names one."""

from typing import TYPE_CHECKING

import pytest
from auto_blacklist_support import entries
from auto_blacklist_text import LIMIT_REASON, added_line
from destroy_resume_support import KindPort
from rent_delivery_support import Site
from rent_lifecycle_support import Voices, rent_at
from rental_selection_support import offer
from rental_selection_terms_support import ASK
from test_rent_delivery import deleter

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.state.deletion_types import Presence
from compute_ops.maintenance import ProgramReport
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_types import RentResult

LATE = 10_000.0
REFUSED = ProviderFailure(FailureCause.OTHER, RejectionCertainty.PROVEN_REJECTED)
NAMED = "The offer names no machine, so nothing was added to the blacklist."


def _rent(site: Site) -> RentResult:
    return rent_at(site, Voices(site.access.root), selection=ASK)


def test_a_key_which_arrives_after_the_limit_lists(tmp_path: Path) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    site.world.stall = LATE
    result = _rent(site)
    assert added_line(LIMIT_REASON) in result.detail
    [entry] = entries(site.access.root)
    assert entry.report == ProgramReport("4242", "")
    assert port.sends == [("instance", "4242")]


def test_a_cleanup_which_fails_keeps_its_warning(tmp_path: Path) -> None:
    port = KindPort([Presence.LIVE], [RuntimeError("SECRET")])
    site = Site(parent=tmp_path, port=port)
    site.world.stall = LATE
    result = _rent(site)
    assert "cleanup failed too" in result.detail
    assert "Deletion of instance vast:4242" in result.detail
    assert added_line(LIMIT_REASON) in result.detail
    assert "SECRET" not in result.detail
    assert len(entries(site.access.root)) == 1


@pytest.mark.parametrize("late", [True, False], ids=["trigger", "refused-create"])
def test_a_quote_without_a_machine(tmp_path: Path, *, late: bool) -> None:
    site = Site(parent=tmp_path, port=deleter())
    site.market.quote = offer(extras={"vast": {}})
    if late:
        site.world.stall = LATE
    else:
        site.instances = [ProviderCallError(REFUSED, "refused")]
    result = _rent(site)
    assert result.delivery is not None
    assert result.delivery.blacklisting is Blacklisting.NOT_APPLICABLE
    assert result.delivery.blacklist_note == (NAMED if late else "")
    assert entries(site.access.root) == ()
