#!/usr/bin/env python3
# Decide which outstanding volume deletes the incoming state still excludes.
"""A reattach exclusion is kept by the same account and exact volume identity."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_compare_types import LostDelete

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.recovery.preflight_types import DeleteExposure, Exposure


def delete_outcomes(
    outgoing: Exposure, incoming: Exposure, accounts: Mapping[str, str]
) -> tuple[tuple[LostDelete, ...], tuple[DeleteExposure, ...]]:
    """Split deletes into lost exclusions and disclosed cross-account ones.

    accounts maps each provider to its incoming account. A known different
    incoming account disjoins the old account's risk; a missing one cannot, so
    the exclusion must be preserved. A debit whose account is unknown is always
    lost: it can match no account and is never shown as a cross-account case.
    Tries may differ; the account and exact volume must stay excluded.
    """
    if not outgoing.volume_deletes:
        return (), ()
    kept = {(d.account, d.identity) for d in incoming.volume_deletes}
    lost: list[LostDelete] = []
    excluded: list[DeleteExposure] = []
    for old in outgoing.volume_deletes:
        now = accounts.get(old.identity.provider)
        if old.account is not None and now not in (None, old.account):
            excluded.append(old)
        elif old.account is None or (old.account, old.identity) not in kept:
            lost.append(LostDelete(old=old, incoming_account=now))
    return tuple(lost), tuple(excluded)
