#!/usr/bin/env python3
# Prove the provider account once per status run, through the run's own client.
"""Lazy, memoised account evidence for restored-pin endpoint checks.

The verifier is the same callable the checked connection takes and receives the
very client that reads the instances. It is invoked at most once per run, and
only when an eligible restored pin needs it; its answer, including a refusal,
is reused for every later entry. With no verifier nothing is ever proven.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from compute_ops.core.restored_commands import RestoredPin
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(slots=True)
class AccountCheck:
    """One status run's account proof: asked on first use, then remembered."""

    client: VastClient
    verify: AccountVerifier | None
    _asked: bool = field(default=False, init=False)
    _proof: VerifiedAccount | None = field(default=None, init=False)

    def proof(self) -> VerifiedAccount | None:
        """Return the proof for this run, or None if it cannot be had."""
        if not self._asked:
            self._asked = True
            self._proof = self._verify()
        return self._proof

    def _verify(self) -> VerifiedAccount | None:
        if self.verify is None:
            return None
        try:
            return self.verify(self.client)
        except VastApiError:
            return None


def account_problem(
    pin: RestoredPin, local: VerifiedAccount, check: AccountCheck | None
) -> str | None:
    """Say why the account evidence cannot back a comparison, if it cannot."""
    fresh = None if check is None else check.proof()
    if fresh is None:
        return "the account was not proven for this status run"
    same = (fresh.provider, fresh.account_id) == (local.provider, local.account_id)
    if not same or pin.target.instance.provider != fresh.provider:
        return "the account proven now is not the account the pin belongs to"
    return None
