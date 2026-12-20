#!/usr/bin/env python3
# Check a forget succeeds when the verifier stamps each proof with a later time.
"""Only the provider and account identity must match after the prompt."""

from dataclasses import dataclass, replace
from itertools import count
from typing import TYPE_CHECKING

from destroy_answers import UNLISTED
from destroy_ledger import recorded
from forget_support import forget
from resource_fixtures import adopted

from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(slots=True)
class Clocked:
    """A verifier that returns the same account, verified a little later each time."""

    account: VerifiedAccount
    ticks: count[int]

    def __call__(self) -> VerifiedAccount:
        """Return the account stamped with the next time."""
        later = self.account.verified_at + next(self.ticks)
        return replace(self.account, verified_at=later)


def test_a_later_verification_time_is_still_the_same_account(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "7", ResourceKind.VOLUME)
    verify = Clocked(place.bound.account, count(1))
    access = replace(place.access, verify=verify)
    forget(replace(place, access=access), ResourceKind.VOLUME, 7, UNLISTED, UNLISTED)
    assert recorded(place) == ()
