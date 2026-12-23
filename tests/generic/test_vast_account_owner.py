#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_account_owner.py
"""Only a positive personal-account match proves who owns the key."""

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from vast_account_owner_support import INSTANT, clock, listing, row, user

from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.account_owner import verify_personal_account

OTHER_ROW = row(id=8, user_id=99, team_id=5)


def test_two_reads_in_order_prove_the_account_and_time_it_afterwards() -> None:
    transport = ScriptedTransport([user(), listing(OTHER_ROW, row(), row(id=9))])

    def after_both() -> int:
        assert len(transport.requests) == 2
        return INSTANT

    proof = verify_personal_account(scripted_client(transport), after_both)
    assert proof == VerifiedAccount("vast", "42", INSTANT)
    assert [
        (request.method, request.url.rsplit("/api/", 1)[1])
        for request in transport.requests
    ] == [("GET", "v0/users/current/"), ("GET", "v0/auth/apikeys/")]


@pytest.mark.parametrize(
    ("key", "key_id", "account"),
    [("first-key", 7, 42), ("rotated-key", 8, 42), ("foreign-key", 9, 43)],
)
def test_the_account_id_follows_the_account_and_not_the_key(
    key: str, key_id: int, account: int
) -> None:
    rows = listing(row(id=key_id, user_id=account))
    transport = ScriptedTransport([user(account, key_id), rows])
    proof = verify_personal_account(scripted_client(transport, key), clock)
    assert proof == VerifiedAccount("vast", str(account), INSTANT)


@pytest.mark.parametrize(
    "extra",
    ["", ', "key_id": null', ', "key_id": true', ', "key_id": "7"', ', "key_id": 7.0'],
)
def test_an_unusable_key_id_proves_nothing(extra: str) -> None:
    reply = ok(f'{{"id": 42{extra}}}')
    transport = ScriptedTransport([reply, listing(row(id=1), row())])
    assert verify_personal_account(scripted_client(transport), clock) is None


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [row(id=8)],
        [row(), row()],
        [row(user_id=43)],
        [row(user_id="42")],
        [row(user_id=None)],
        [{"id": 7, "team_id": None}],
        [{"id": 7, "user_id": 42}],
        [row(team_id=0)],
        [row(team_id=5)],
        [row(team_id="")],
        [row(team_id=False)],
        [row(), {"user_id": 42}],
        [row(), row(id=None)],
        [row(), row(id=True)],
        [row(), row(id="8")],
        [row(), None],
        [row(), "SECRET-ROW-KEY-MATERIAL"],
    ],
)
def test_a_listing_that_does_not_establish_the_owner_is_unproven(
    rows: list[object],
) -> None:
    transport = ScriptedTransport([user(), listing(*rows)])
    assert verify_personal_account(scripted_client(transport), clock) is None


def test_a_boolean_owner_is_not_account_one() -> None:
    transport = ScriptedTransport([user(account=1), listing(row(user_id=True))])
    assert verify_personal_account(scripted_client(transport), clock) is None
