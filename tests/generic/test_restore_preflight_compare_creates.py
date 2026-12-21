#!/usr/bin/env python3
# Check that only an exact, still-unresolved attempt preserves an outgoing create.
"""An ID alone, another account or a weaker status never settles an attempt."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, VOLUME
from restore_compare_exposure import exposure
from restore_compare_support import NEW, create

from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_compare_types import Field, LostCreate
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote

KINDS = pytest.mark.parametrize("quote", [INSTANCE, VOLUME])
UNRESOLVED = (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR)


@KINDS
@pytest.mark.parametrize("status", UNRESOLVED)
def test_identical_unresolved_create_is_preserved(
    quote: Quote, status: AttemptStatus
) -> None:
    old = create(1, quote, status)
    result = compare(exposure(creates=(old,)), exposure(creates=(old,)))
    assert not result.blocked
    assert result.lost_creates == ()


@KINDS
def test_absent_create_is_lost_not_settled(quote: Quote) -> None:
    old = create(1, quote)
    result = compare(exposure(creates=(old,)), exposure())
    assert result.blocked
    assert result.lost_creates == (LostCreate(old=old, found=None, differs=()),)


def test_unconfirmed_may_become_unclear_but_never_the_reverse() -> None:
    sent = create(1, status=AttemptStatus.UNCONFIRMED)
    unclear = create(1, status=AttemptStatus.UNCLEAR)
    assert not compare(exposure(creates=(sent,)), exposure(creates=(unclear,))).blocked
    back = compare(exposure(creates=(unclear,)), exposure(creates=(sent,)))
    assert back.lost_creates[0].differs == (Field.STATUS,)


@pytest.mark.parametrize(
    "status",
    [AttemptStatus.CONFIRMED, AttemptStatus.ABANDONED, AttemptStatus.RELEASED],
)
def test_settled_incoming_attempt_does_not_preserve_uncertainty(
    status: AttemptStatus,
) -> None:
    old, incoming = create(1), create(1, status=status)
    result = compare(exposure(creates=(old,)), exposure(creates=(incoming,)))
    assert result.lost_creates == (
        LostCreate(old=old, found=incoming, differs=(Field.STATUS,)),
    )


def test_same_local_id_in_another_account_is_not_proof() -> None:
    old, other = create(1), create(1, account=NEW)
    result = compare(exposure(creates=(old,)), exposure(creates=(other,)))
    assert result.lost_creates == (
        LostCreate(old=old, found=other, differs=(Field.ACCOUNT,)),
    )


def test_a_different_attempt_with_the_same_terms_is_absence() -> None:
    result = compare(exposure(creates=(create(1),)), exposure(creates=(create(2),)))
    assert result.lost_creates[0].found is None
