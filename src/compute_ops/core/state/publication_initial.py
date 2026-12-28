#!/usr/bin/env python3
# Imported by compute_ops.core.state.publication to seal a first installation.
"""State what a new installation must hold, without reading its database."""

from typing import TYPE_CHECKING

from compute_ops.core.state.blacklist_writes import columns
from compute_ops.core.state.publication_seal import Evidence, inventory
from compute_ops.core.state.schema import TABLES, StateError

if TYPE_CHECKING:
    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.core.state.publication_seal import Row
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


def initial(
    stamp: Stamp, proof: VerifiedAccount, entry: BlacklistEntry | None = None
) -> Evidence:
    """Derive the initial inventory from verified inputs, not the new database.

    ``entry`` is the blacklist entry to expect, with its text already bounded.
    """
    if stamp.revision != 1 or proof.provider != "vast":
        message = "Expected initial Vast installation and revision"
        raise StateError(message)
    rows: dict[str, tuple[Row, ...]] = {
        "binding": ((proof.provider, proof.account_id, proof.verified_at),),
        "installation": ((1, stamp.installation_id, 1, proof.provider),),
    }
    if entry is not None:
        rows["blacklist"] = (columns(entry),)
    return Evidence(stamp, tuple(inventory(rows.get(t, ())) for t in TABLES), ())
