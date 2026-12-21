#!/usr/bin/env python3
# Check that a volume-delete reattach exclusion survives only for the same account.
"""A missing incoming account cannot be assumed to be a switch; tries may differ."""

from restore_compare_exposure import delete, exposure
from restore_compare_support import NEW, OLD, PROVIDER, create

from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_compare_types import LostDelete


def test_same_account_exclusion_is_preserved_whatever_the_try() -> None:
    old = delete(1, ordinal=2)
    result = compare(
        exposure(deletes=(old,)), exposure(deletes=(delete(1, ordinal=1),))
    )
    assert not result.blocked


def test_every_dispatch_of_one_volume_is_kept_by_one_exclusion() -> None:
    first, second = delete(1, ordinal=1), delete(1, ordinal=2)
    result = compare(
        exposure(deletes=(first, second)), exposure(deletes=(delete(1, ordinal=3),))
    )
    assert not result.blocked


def test_lost_same_account_exclusion_blocks() -> None:
    old = delete(1)
    result = compare(exposure(deletes=(old,)), exposure(deletes=(delete(2),)))
    assert result.lost_deletes == (LostDelete(old=old, incoming_account=OLD),)
    assert result.blocked


def test_each_lost_dispatch_is_reported() -> None:
    first, second = delete(1, ordinal=1), delete(1, ordinal=2)
    result = compare(exposure(deletes=(first, second)), exposure())
    assert [d.old for d in result.lost_deletes] == [first, second]


def test_missing_incoming_account_fails_closed() -> None:
    old = delete(1)
    result = compare(exposure(deletes=(old,)), exposure(accounts=()))
    assert result.lost_deletes == (LostDelete(old=old, incoming_account=None),)
    assert result.transitions == ()


def test_known_other_account_is_disclosed_not_blocking() -> None:
    old = delete(1)
    incoming = exposure(accounts=((PROVIDER, NEW),), deletes=(delete(1, NEW),))
    result = compare(exposure(deletes=(old,)), incoming)
    assert result.excluded_deletes == (old,)
    assert result.lost_deletes == ()
    assert not result.blocked


def test_other_account_exclusion_never_preserves_the_old_one() -> None:
    old = delete(1)
    incoming = exposure(accounts=((PROVIDER, OLD),), deletes=(delete(1, NEW),))
    assert compare(exposure(deletes=(old,)), incoming).lost_deletes[0].old == old


def test_cross_account_change_cannot_waive_an_unresolved_create() -> None:
    old = create(1)
    incoming = exposure(accounts=((PROVIDER, NEW),), creates=(create(1, account=NEW),))
    result = compare(exposure(creates=(old,)), incoming)
    assert result.blocked
    assert result.needs_account_consent


def test_debit_with_unreadable_account_is_always_lost_and_shown() -> None:
    old = delete(1, None, ordinal=2)
    for incoming in (
        exposure(deletes=(delete(1, OLD),)),
        exposure(accounts=((PROVIDER, NEW),), deletes=(delete(1, NEW),)),
        exposure(accounts=(), deletes=(delete(1, None),)),
    ):
        result = compare(exposure(deletes=(old,)), incoming)
        assert [d.old for d in result.lost_deletes] == [old]
        assert result.excluded_deletes == ()
        assert result.blocked
