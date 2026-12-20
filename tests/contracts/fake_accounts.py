#!/usr/bin/env python3
# Model account sessions separately from the token that grants read access.
"""An independent account and SSH directory for the offline fake provider."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class KeyRecord:
    """One user's registration, optionally missing ownership or key material."""

    user: str | None
    public_key: str | None


@dataclass(frozen=True, slots=True, repr=False)
class FakeAccounts:
    """Rotate credentials without copying identity or key state into a token."""

    subjects: Mapping[str, str]
    keys: Mapping[str, tuple[KeyRecord, ...]]

    def user(self, token: str) -> str | ProviderFailure:
        """Return the authenticated subject, not a local inventory binding."""
        user = self.subjects.get(token)
        return user if user is not None else ProviderFailure(FailureCause.AUTH)

    def registered(self, token: str, public_key: str) -> bool | ProviderFailure:
        """Read all available key records before returning present or absent."""
        user = self.user(token)
        if isinstance(user, ProviderFailure):
            return user
        rows = self.keys.get(user)
        if rows is None:
            return ProviderFailure(FailureCause.ACCESS_DENIED)
        return _match_records(rows, user, public_key)


def _match_records(
    rows: tuple[KeyRecord, ...], user: str, public_key: str
) -> bool | ProviderFailure:
    """Return a match only after rejecting every conflicting record."""
    wanted = public_key.split(maxsplit=2)[:2]
    found = False
    for row in rows:
        if row.user != user or row.public_key is None:
            return ProviderFailure(FailureCause.UNREADABLE_RESPONSE)
        found |= row.public_key.split(maxsplit=2)[:2] == wanted
    return found
