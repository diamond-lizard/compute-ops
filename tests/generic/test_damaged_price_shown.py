#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_price_shown.py
"""A damaged price is named, and never estimated or saved."""

import sqlite3
from contextlib import closing
from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from common_render_rows import volume_row
from common_render_support import Parts, decoded, report
from common_render_text_support import markdown, table_rows

from compute_ops.core.adoption_charges import accepted
from compute_ops.core.rental_charge_choice import describe
from compute_ops.core.state.adoption_lookup import Candidate, Disposition
from compute_ops.core.state.exposure import accepted_rate
from compute_ops.core.state.term_rows import store_terms
from compute_ops.core.state.terms import Quote, VolumeTerms

if TYPE_CHECKING:
    from destroy_support import Site

pytest_plugins = ("installed_fixtures",)

DAMAGED = "unknown (the saved price is damaged)"


def priced(monthly: str | None = "0.2", hourly: str | None = "0.001") -> Quote:
    """Build storage terms as read; None stands for a damaged saved price."""
    month = None if monthly is None else Decimal(monthly)
    hour = None if hourly is None else Decimal(hourly)
    return Quote("cap", "USD", VolumeTerms(10, month, hour, 20))


def test_a_damaged_monthly_price_gives_no_estimate_and_a_partial_total() -> None:
    healthy = volume_row("1", quote=priced(), size=10)
    broken = volume_row("2", quote=priced(monthly=None), size=10)
    found = report(Parts(resources=(healthy, broken)))
    document = decoded(found)
    first, row = document["resources"]
    assert "damaged" not in first["terms"]
    assert row["terms"]["price_per_gb_month"] is None
    assert row["terms"]["quoted_hourly"] == "0.001"
    assert row["terms"]["damaged"] == ["price_per_gb_month"]
    assert row["projection"] is None
    (total,) = document["cost_totals"]
    assert Decimal(total["amount"]) == 2
    assert (total["included"], total["missing"], total["partial"]) == (1, 1, True)
    text = markdown(found)
    _, shown = table_rows(text, "Resources")
    assert (shown["Accepted"], shown["Monthly (accepted)"]) == (DAMAGED, "-")
    assert "partial, 1 volume(s) without a comparable projection" in text


def test_a_damaged_hourly_price_keeps_the_monthly_one() -> None:
    row = volume_row("1", quote=priced(hourly=None), size=10)
    found = report(Parts(resources=(row,)))
    (shown,) = decoded(found)["resources"]
    assert shown["terms"]["price_per_gb_month"] == "0.2"
    assert shown["terms"]["quoted_hourly"] is None
    assert shown["terms"]["damaged"] == ["quoted_hourly"]
    assert Decimal(shown["projection"]["amount"]) == 2
    (cells,) = table_rows(markdown(found), "Resources")
    assert cells["Accepted"] == "0.2/GB-month USD"


def test_an_adoption_names_a_damaged_price() -> None:
    quote = priced(monthly=None)
    said = accepted(Candidate(Disposition.MANUAL, "a" * 32, (), quote))
    assert f"storage {DAMAGED}; storage 0.001 USD/hour" in said


def test_the_charge_question_names_a_damaged_price(installed_site: Site) -> None:
    rate = accepted_rate(priced(monthly=None))
    found = rc.scene(installed_site)
    first, *rest = found.items
    item = replace(first, fact=replace(first.fact, accepted=rate))
    said = describe(replace(found, items=(item, *rest)), "compute-ops")
    assert f"accepted rate {DAMAGED}" in said


@pytest.mark.parametrize("quote", [priced(monthly=None), priced(hourly=None)])
def test_an_unknown_price_is_never_saved(quote: Quote) -> None:
    with (
        closing(sqlite3.connect(":memory:")) as db,
        pytest.raises(ValueError, match="Missing published price"),
    ):
        store_terms(db, "a" * 32, quote.terms, None, None)
