#!/usr/bin/env python3
# Check what changes while the operator thinks is refused, leaving no trust behind.
"""Endpoint, account, observed key and local recovery mode, each after the answer."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from checked_support import ACCOUNT
from host_key_scene import line
from host_key_state import frozen, recovering, trusts
from record_host_key_fixtures import bare
from record_host_key_support import record, refuses
from retrieval_support import INSTANCE_ANSWER

from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path

MOVED = '{"instances": {"id": 9, "ssh_host": "moved", "ssh_port": 101}}'
OTHER = VerifiedAccount("vast", "8", ACCOUNT.verified_at)


@pytest.mark.parametrize(
    ("replies", "accounts", "match"),
    [
        ((INSTANCE_ANSWER, MOVED), (ACCOUNT,), "provider endpoint"),
        ((INSTANCE_ANSWER, INSTANCE_ANSWER), (ACCOUNT, OTHER), "account"),
    ],
)
def test_a_changed_endpoint_or_account_after_the_answer_is_refused(
    tmp_path: Path,
    replies: tuple[str, ...],
    accounts: tuple[VerifiedAccount, ...],
    match: str,
) -> None:
    this, operator = bare(tmp_path, replies=replies, accounts=accounts), Operator()
    refuses(this, match, operator)
    assert operator.asked == 1


def test_a_different_key_observed_after_the_answer_is_refused(tmp_path: Path) -> None:
    this = bare(tmp_path)
    operator = Operator(during=lambda: this.observer.answers.append(line("other")))
    refuses(this, "not provably", operator, error=UnverifiedPinError)
    assert operator.asked == 1


def test_a_recovery_started_after_the_answer_is_refused_and_kept(
    tmp_path: Path,
) -> None:
    this, seen = bare(tmp_path), []

    def restore() -> None:
        recovering(this.root, this.account)
        seen.append(frozen(this))

    with pytest.raises(StateError, match="changed since it was shown"):
        record(this, Operator(during=restore))
    assert frozen(this) == seen[0]
    assert not trusts(this, "SHA256:first")
