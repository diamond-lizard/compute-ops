#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_blacklist_recheck.py
"""A machine listed after the preview is refused at each later recheck."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from blacklist_support import (
    REFUSAL,
    UNSTAMPED,
    added,
    by_operator,
    revision,
    tampered,
)
from readiness_fakes import INSTANCE, VOLUME
from rent_delivery_support import Site, plan_of
from rent_lifecycle_support import Voices, rent_at
from rental_selection_terms_support import ASK
from test_rent_delivery import deleter, go
from test_rent_delivery_recheck import after

from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class Meanwhile(Voices):
    """Answer the questions, but first run ``change`` while consent waits."""

    change: Callable[[], object]

    def answer(self, who: str, prompt: str) -> str:
        """Run the change at the consent question only."""
        if who == "consent":
            self.change()
        return Voices.answer(self, who, prompt)


@pytest.mark.parametrize("stamped", [True, False], ids=["stamped", "unstamped"])
def test_a_machine_listed_after_the_preview_is_named_and_nothing_is_sent(
    tmp_path: Path, *, stamped: bool
) -> None:
    site = Site(parent=tmp_path, port=None)
    voices = Meanwhile(site.access.root)
    voices.change = (
        partial(added, site.bound, by_operator(20))
        if stamped
        else partial(tampered, site.access.root, UNSTAMPED)
    )
    before = revision(site.bound)
    with pytest.raises(SelectionError) as caught:
        rent_at(site, voices, advance=False, selection=ASK)
    assert caught.value.reason is Refusal.BLACKLIST
    assert str(caught.value) == REFUSAL
    assert (voices.asked, site.instance_orders) == ([("consent", False)], [])
    assert (revision(site.bound) > before) is stamped


def test_another_machine_listed_after_the_preview_only_asks_for_a_new_one(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=None)
    voices = Meanwhile(site.access.root)
    voices.change = partial(added, site.bound, by_operator(21))
    done = rent_at(site, voices, advance=False, selection=ASK)
    assert (done.status, site.instance_orders) == (Status.STALE, [])


def test_a_machine_listed_during_a_rate_wait_is_not_asked_for_again(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=None)
    listing = partial(tampered, site.access.root, UNSTAMPED)
    site.instances = [after(listing, None), INSTANCE]
    done = go(site, plan_of(site, ASK))
    assert (done.status, len(site.instance_orders)) == (Delivered.REFUSED, 1)
    assert REFUSAL in done.detail


def test_a_machine_listed_during_the_volume_create_gets_no_instance(
    tmp_path: Path,
) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    listing = partial(tampered, site.access.root, UNSTAMPED)
    site.volumes = [after(listing, VOLUME)]
    done = go(site, plan_of(site))
    assert (done.status, site.instance_orders) == (Delivered.FAILED, [])
    assert REFUSAL in done.detail
    assert port.sends == [("volume", "0011")]
