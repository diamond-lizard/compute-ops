#!/usr/bin/env python3
# Imported by forced forgetting: what it needs from the provider and how it asks.
"""One complete listing answers for every ID and label at once."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.forget_report import labels

if TYPE_CHECKING:
    from compute_ops.core.forget_forced_look import Look


class Listing(Protocol):
    """Look for IDs and labels in one complete instance listing."""

    def listed(
        self, ids: frozenset[str], labels: frozenset[str]
    ) -> frozenset[str] | None:
        """Name what is listed, or return None if the listing cannot say."""
        ...


def sought(port: Listing, shown: Look) -> frozenset[str] | None:
    """Look for every ID found and the target's labels."""
    return port.listed(shown.records.ids, labels(shown.records))
