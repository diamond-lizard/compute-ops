#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_blacklist.py
"""A listed or uncheckable machine is refused before anybody is asked or paid."""

from typing import TYPE_CHECKING

import pytest
from blacklist_support import REFUSAL, added, by_operator, tampered
from rent_delivery_support import Site
from rent_lifecycle_support import Voices, rent_at
from rental_selection_support import offer
from rental_selection_terms_support import ASK

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError

if TYPE_CHECKING:
    from pathlib import Path


def refused(site: Site, voices: Voices, *, advance: bool = False) -> str:
    """Rent, expect the blacklist to refuse with nothing sent, return the text."""
    with pytest.raises(SelectionError) as caught:
        rent_at(site, voices, advance=advance, selection=ASK)
    assert caught.value.reason is Refusal.BLACKLIST
    assert site.instance_orders == []
    return str(caught.value)


@pytest.mark.parametrize("advance", [False, True])
def test_a_listed_machine_is_refused_before_consent(
    tmp_path: Path, *, advance: bool
) -> None:
    site = Site(parent=tmp_path, port=None)
    added(site.bound, by_operator(20))
    voices = Voices(site.access.root)
    assert refused(site, voices, advance=advance) == REFUSAL
    assert voices.asked == []


def test_other_listed_machines_do_not_block_a_rental(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    added(site.bound, by_operator(21), by_operator(20, "other"))
    done = rent_at(site, Voices(site.access.root), selection=ASK)
    assert (done.status, len(site.instance_orders)) == (Status.RENTED, 1)


@pytest.mark.parametrize(
    "damage",
    [
        "UPDATE blacklist SET added_by = 'someone'",
        "UPDATE blacklist SET reason = CAST(X'ff' AS TEXT)",
    ],
    ids=["damaged-row", "broken-utf-8"],
)
def test_an_unreadable_entry_of_any_machine_refuses(
    tmp_path: Path, damage: str
) -> None:
    site = Site(parent=tmp_path, port=None)
    added(site.bound, by_operator(7))
    tampered(site.access.root, damage)
    voices = Voices(site.access.root)
    text = refused(site, voices)
    assert text.startswith(
        "renting is refused because the machine blacklist cannot be read: "
    )
    assert text.endswith(" No instance was created.")
    assert voices.asked == []


def test_a_quote_without_a_machine_is_refused_once_the_provider_has_entries(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=None)
    site.market.quote = offer(extras={"vast": {}})
    added(site.bound, by_operator(7))
    assert "the offer names no machine" in refused(site, Voices(site.access.root))


def test_a_quote_without_a_machine_passes_another_providers_entries(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=None)
    site.market.quote = offer(extras={"vast": {}})
    added(site.bound, by_operator(7, "other"))
    done = rent_at(site, Voices(site.access.root), selection=ASK)
    assert done.status is Status.RENTED
