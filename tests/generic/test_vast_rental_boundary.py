#!/usr/bin/env python3
# Check the refusals and wire hygiene of the Vast rental before and at its one create.
"""Each refusal leaves the wire without a create; wire text never reaches a result."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from rental_selection_support import mounted
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import OFFER

from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    RejectionCertainty,
)
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.rental_adapter_runtime import provider_error
from compute_ops.providers.vast.vast_errors import ApiStatusError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_types import RentalSelection

ELSEWHERE = VerifiedAccount("vast", "another:owner", 1_700_000_000_000_000)


def refused(rig: Rig, why: Refusal, selection: RentalSelection = ASK) -> None:
    with pytest.raises(SelectionError) as caught:
        rig.rent(selection)
    assert caught.value.reason is why
    assert not rig.wire.sent("PUT")


def test_a_different_account_after_consent_sends_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    with pytest.raises(SelectionError) as caught:
        rig.rent(change=lambda rig: setattr(rig.owner, "account", ELSEWHERE))
    assert caught.value.reason is Refusal.ACCOUNT
    assert not rig.wire.sent("PUT")


def test_an_unverifiable_account_touches_no_wire_at_all(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.owner.account = None
    refused(rig, Refusal.ACCOUNT)
    assert rig.wire.requests == []


def test_an_unprovable_attachment_is_refused_before_any_create(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    refused(rig, Refusal.VOLUME, replace(ASK, policy=mounted(), new_volume_gb=128))


@pytest.mark.parametrize(
    "offers",
    [
        [OFFER, {**OFFER, "dph_total": 0.1}],
        [{**OFFER, "ask_contract_id": 78}],
        [{**OFFER, "dph_total": None}],
    ],
    ids=["duplicate", "contradictory-id", "unknown-price"],
)
def test_an_inexact_offer_is_refused_before_any_create(
    tmp_path: Path, offers: list[dict[str, object]]
) -> None:
    rig = Rig(tmp_path)
    rig.wire.offers = offers
    refused(rig, Refusal.QUOTE)


def test_a_rate_limit_is_never_read_as_a_proven_rejection() -> None:
    error = ApiStatusError("create an instance", 429, None, "SECRET-WIRE-TEXT")
    raised = provider_error(error)
    assert raised.failure.cause is FailureCause.RATE_LIMIT
    assert raised.failure.rejection is RejectionCertainty.UNKNOWN
    assert "SECRET" not in str(raised)


@pytest.mark.parametrize("consents", [0, 1], ids=["first-read", "after-consent"])
def test_a_gone_offer_is_refused_before_any_create(
    tmp_path: Path, consents: int
) -> None:
    rig, asked = Rig(tmp_path), list[Rig]()
    rig.wire.offers = [OFFER] * consents

    def withdraw(rig: Rig) -> None:
        asked.append(rig)
        rig.wire.offers.clear()

    with pytest.raises(SelectionError, match="no longer on the market") as caught:
        rig.rent(change=withdraw)
    assert caught.value.reason is Refusal.QUOTE
    reads = [r for r in rig.wire.sent("POST") if r.url.endswith("/api/v0/bundles/")]
    assert (len(asked), len(reads)) == (consents, consents + 1)
    assert not rig.wire.sent("PUT")
