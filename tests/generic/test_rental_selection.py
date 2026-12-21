#!/usr/bin/env python3
# Check selection against real state and scripted providers, with make pytest.
"""Prepare and recheck read-only; any unverified or changed fact refuses."""

from typing import TYPE_CHECKING

import pytest
from fake_access import nothing_recorded
from rental_selection_market_support import NEW, Market, selection_ports
from rental_selection_state_support import blocked, installed, other_install
from rental_selection_support import key, offer, rate
from rental_selection_terms_support import ASK, refusal

from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import Refusal
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.key_registration import key_material
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path

type Account = VerifiedAccount | ProviderFailure
FOREIGN = VerifiedAccount("vast", "0002:other", 1)


def test_a_first_selection_is_read_only_and_checks_in_order(tmp_path: Path) -> None:
    access, bound = installed(tmp_path)
    market = Market()
    prepared = select_rental(access, selection_ports(market), ASK)
    assert market.calls == ["access", "keys", "quote 77"]
    assert (prepared.terms.handle, prepared.key) == ("77", key_material(key("a")))
    assert (prepared.policy, prepared.observed) == (ASK.policy, bound.first)
    assert local_evidence(bound.root).observed == bound.first
    assert nothing_recorded(bound.root)


def test_unsupported_volumes_are_refused_before_any_network_call(
    tmp_path: Path,
) -> None:
    market = Market()
    assert blocked(tmp_path, market, NEW, supports=False) is Refusal.CAPABILITY
    assert market.calls == []


@pytest.mark.parametrize("account", [FOREIGN, ProviderFailure(FailureCause.AUTH)])
def test_a_bad_account_stops_before_pricing(tmp_path: Path, account: Account) -> None:
    market = Market(account=account)
    assert blocked(tmp_path, market) is Refusal.ACCOUNT
    assert market.calls == ["access"]


@pytest.mark.parametrize(
    ("market", "why"),
    [
        (Market(registered=()), Refusal.KEY_MISSING),
        (Market(failing=True), Refusal.KEY_UNCHECKED),
    ],
)
def test_a_bad_key_blocks_spending(
    tmp_path: Path, market: Market, why: Refusal
) -> None:
    assert blocked(tmp_path, market) is why
    assert "quote 77" not in market.calls


@pytest.mark.parametrize(
    ("market", "why"),
    [
        (Market(quote=offer(hourly_price=rate("0.5", "hour"))), Refusal.CHANGED),
        (Market(configured=key("b")), Refusal.CHANGED),
        (
            Market(quote=offer(handle="78", hourly_price=rate("0.1", "hour"))),
            Refusal.QUOTE,
        ),
    ],
)
def test_a_recheck_refuses_changes_and_substitutes(
    tmp_path: Path, market: Market, why: Refusal
) -> None:
    access, _ = installed(tmp_path)
    accepted = select_rental(access, selection_ports(Market()), ASK)
    ports = selection_ports(market)
    got = refusal(lambda: select_rental(access, ports, ASK, accepted=accepted))
    assert got is why


def test_a_recheck_in_another_installation_is_refused_before_pricing(
    tmp_path: Path,
) -> None:
    access, _ = installed(tmp_path)
    accepted = select_rental(access, selection_ports(Market()), ASK)
    market, elsewhere = Market(), other_install(tmp_path)
    ports = selection_ports(market)
    got = refusal(lambda: select_rental(elsewhere, ports, ASK, accepted=accepted))
    assert (got, market.calls) == (Refusal.CHANGED, ["access"])
