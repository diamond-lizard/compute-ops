#!/usr/bin/env python3
# Check a rental is refused when the live offer differs from the accepted terms.
"""Nothing further is sent once an accepted rate or bandwidth has changed."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from fake_rental import SETTINGS, offer_answer
from fake_transport import ok
from refusal_support import refused

from compute_ops.core.offer_changed import OfferChangedError
from compute_ops.core.state.terms import Applicability, Bandwidth, InstanceTerms, Quote
from compute_ops.providers.vast.offer_validation import OfferGoneError
from compute_ops.providers.vast.rent_terms import RentalTerms

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("changes", "what"),
    [
        ({"dph_total": 0.5}, "hourly rate was accepted as 0.4 but is now 0.5"),
        ({"inet_down_cost": 0.02}, "inbound bandwidth was accepted as 0.01"),
        ({"inet_down_cost": None}, "inbound bandwidth was accepted as 0.01"),
        ({"inet_up_cost": 0.002}, "outbound bandwidth was accepted as not appl"),
        ({"disk_space": 32.0}, "disk allocation was accepted as 64GB"),
    ],
)
def test_a_live_offer_unlike_the_accepted_terms_is_refused_before_any_send(
    tmp_path: Path, changes: dict[str, object], what: str
) -> None:
    answers = [ok(offer_answer(**changes))]
    transport, clean = refused(tmp_path, answers, OfferChangedError, what)
    assert len(transport.requests) == 1
    assert clean


def test_an_offer_that_changes_after_consent_is_refused_under_the_writer(
    tmp_path: Path,
) -> None:
    answers = [ok(offer_answer()), ok(offer_answer(dph_total=0.5))]
    transport, clean = refused(tmp_path, answers, OfferChangedError, "search again")
    assert [item.method for item in transport.requests] == ["POST", "POST"]
    assert clean


def test_an_offer_that_vanishes_after_consent_is_refused_not_replaced(
    tmp_path: Path,
) -> None:
    answers = [ok(offer_answer()), ok('{"offers": []}')]
    transport, clean = refused(tmp_path, answers, OfferGoneError, "no longer")
    assert len(transport.requests) == 2
    assert clean


def test_an_accepted_bandwidth_unit_other_than_the_live_one_is_refused(
    tmp_path: Path,
) -> None:
    per_tb = Bandwidth(Applicability.PUBLISHED, Decimal("0.01"), "TB")
    none = Bandwidth(Applicability.NOT_APPLICABLE)
    terms_in_tb = InstanceTerms(64, Decimal("0.4"), per_tb, none)
    accepted = RentalTerms(Quote("77", "USD", terms_in_tb), None, SETTINGS)
    transport, clean = refused(
        tmp_path,
        [ok(offer_answer())],
        OfferChangedError,
        "inbound bandwidth unit was accepted as TB but is now GB",
        terms=accepted,
    )
    assert len(transport.requests) == 1
    assert clean
