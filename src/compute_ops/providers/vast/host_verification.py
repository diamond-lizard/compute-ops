#!/usr/bin/env python3
# Read an offer's host verification status and compare it with what was asked.
"""Vast reports ``verification`` as text; ``verified`` is only a search filter."""

from collections import Counter
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable

    from compute_ops.providers.base.provider_quotes import ProviderDetails
    from compute_ops.providers.vast.vast_payloads import Record

DOCUMENTED: Final = ("verified", "deverified", "unverified")
UNKNOWN: Final = "unknown"
_CHECK: Final = "Check vast.verification for each offer."


def host_verification(record: Record) -> str:
    """Return the documented status exactly as written, else ``unknown``."""
    value = record.get("verification")
    return value if isinstance(value, str) and value in DOCUMENTED else UNKNOWN


def verification_warnings(
    offers: Iterable[ProviderDetails], *, wanted: bool | None
) -> list[str]:
    """Return warnings for returned offers that do not show the asked status."""
    if wanted is None:
        return []
    seen = Counter(details["vast"]["verification"] for details in offers)
    asked = f"vast.verified={'true' if wanted else 'false'}"
    contrary = ("deverified", "unverified") if wanted else ("verified",)
    found: list[str] = []
    if count := sum(seen[status] for status in contrary):
        found.append(
            f"Warning: returned offers that are {' or '.join(contrary)} despite "
            f"{asked}: {count}. {_CHECK}"
        )
    if count := seen[UNKNOWN]:
        found.append(
            f"Warning: returned offers with unknown verification, so {asked} is "
            f"unconfirmed: {count}. {_CHECK}"
        )
    return found
