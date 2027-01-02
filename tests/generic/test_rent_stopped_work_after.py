#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_stopped_work_after.py
"""A failure after earlier work keeps its type and carries what that work did."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST
from destroy_resume_support import KindPort, strand
from port_support import at
from rent_lifecycle_support import Voices, rent_at
from rent_preview_support import Scene, preview
from stopped_work_support import CHECK, FULL, FailingMarket, noted
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.rent_types import Status
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.providers.base.identity import ResourceId

pytest_plugins = ("installed_fixtures",)


@pytest.mark.parametrize("kind", [OSError, KeyboardInterrupt])
def test_a_failed_offer_read_carries_the_earlier_work(
    installed_site: Site, kind: type[BaseException]
) -> None:
    strand(installed_site, at())
    port = KindPort([Presence.ABSENT])
    scene = Scene(installed_site.access, installed_site.bound.account, port=port)
    scene.market = FailingMarket(failure=kind(FULL))
    with pytest.raises(kind, match=FULL) as caught:
        preview(scene)
    said = noted(caught.value)
    assert f"Earlier work done before the run stopped; {CHECK}:" in said
    assert "Earlier deletion: " in said
    assert "vast:9" in said
    assert scene.listing.reads == 1
    assert scene.market.calls[-1].startswith("quote ")


def test_a_failure_without_earlier_work_carries_no_note(installed_site: Site) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)
    scene.market = FailingMarket(failure=OSError(FULL))
    with pytest.raises(OSError, match=FULL) as caught:
        preview(scene)
    assert noted(caught.value) == ""
    assert scene.market.calls[-1].startswith("quote ")


def test_a_fresh_retry_which_fails_keeps_what_was_noted(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)
    market = site.market = FailingMarket()

    def lose() -> ResourceId:
        error = OSError(FULL)
        error.add_note("noted on the failure")
        market.failure = error
        raise LOST

    site.instances[0] = lose
    voices = Voices(site.bound.root, {"retry": "retry"})
    result = rent_at(site, voices, sessions=sessions(site))
    assert len(result.earlier) == 1
    assert result.status is Status.FOLLOW_UP
    assert f"{FULL}\nnoted on the failure\nThe fresh retry stopped" in result.detail
    assert len(site.instance_orders) == 1
