#!/usr/bin/env python3
# Check the account is proven only by the verifier that reads the same Vast client.
"""No proof, a changed proof or a stale binding refuses with nothing recorded."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_fakes import FREE, OWNED
from vast_adoption_support import adopt_it, later_page, scene, state_of

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.adoption import vast_adoption

if TYPE_CHECKING:
    from pathlib import Path

INSTANCE = ResourceKind.INSTANCE
OTHER = VerifiedAccount("vast", "0002:other", 1)


def test_the_verifier_gets_the_exact_scripted_client_before_and_after_consent(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, later_page() * 2)
    adopt_it(this, INSTANCE, "9", Operator())
    assert len(this.verifier.clients) == 2
    assert all(client is this.access.client for client in this.verifier.clients)
    assert this.verifier.probes == [FREE, OWNED]


def test_the_state_access_proves_the_account_only_through_that_verifier(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, [])
    state = vast_adoption(this.access, Operator().confirmation()).access
    assert state.verify() == this.place.bound.account
    assert state.root == this.place.bound.root
    assert this.verifier.clients == [this.access.client]
    assert not this.transport.requests


@pytest.mark.parametrize(
    ("proofs", "match", "calls"),
    [
        ([None], "could not be shown to belong", 0),
        ([OTHER], "Account binding mismatch", 0),
    ],
)
def test_an_unverifiable_or_unbound_account_is_refused_before_asking(
    tmp_path: Path, proofs: list[VerifiedAccount | None], match: str, calls: int
) -> None:
    this, operator = scene(tmp_path, later_page(), proofs), Operator()
    before = state_of(this)
    with pytest.raises(StateError, match=match):
        adopt_it(this, INSTANCE, "9", operator)
    assert (operator.asked, len(this.transport.requests)) == (0, calls)
    assert state_of(this) == before


def test_a_proof_that_changes_after_consent_refuses_before_reading_again(
    tmp_path: Path,
) -> None:
    this, operator = scene(tmp_path, later_page()), Operator()
    this.verifier.replies[:] = [this.place.bound.account, OTHER]
    before = state_of(this)
    with pytest.raises(StateError, match="account changed"):
        adopt_it(this, INSTANCE, "9", operator)
    assert (operator.asked, len(this.transport.requests)) == (1, 3)
    assert state_of(this) == before
