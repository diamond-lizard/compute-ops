#!/usr/bin/env python3
# Imported by compute_ops.cli.search_run once the offers have been found.
"""Hide or mark the offers on blacklisted machines; a search never needs the list."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.config.local_inputs import local_state_dir
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.reports.report_text import line_safe
from compute_ops.maintenance import read_blacklist
from compute_ops.types import StateError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.cli.search_listing import Listing
    from compute_ops.config.effective_values import Inputs
    from compute_ops.core.state.blacklist_types import Machine

# Whatever keeps the list from being read; the offers are then all shown.
_UNREADABLE = (ConfigError, StateError, sqlite3.Error, OSError, ValueError)


def _marked(listing: Listing, reasons: Mapping[Machine, str], *, show: bool) -> Listing:
    """Give each offer its entry's reason, or leave the listed ones out."""
    found = [None if m is None else reasons.get(m) for m in listing.machines]
    kept = [at for at, reason in enumerate(found) if show or reason is None]
    cells = [listing.cells[at] for at in kept]
    headings = listing.headings
    if show:
        headings = (*headings, "Blacklisted")
        cells = [(*listing.cells[at], found[at]) for at in kept]
    return replace(
        listing,
        records=tuple(
            {**listing.records[at], "blacklist_reason": found[at]} for at in kept
        ),
        headings=headings,
        cells=tuple(cells),
        extras=tuple(listing.extras[at] for at in kept),
        machines=tuple(listing.machines[at] for at in kept),
        hidden=len(found) - len(kept),
    )


def screened(listing: Listing, inputs: Inputs, *, show: bool) -> Listing:
    """Apply the blacklist under ``state_dir``; takes no writer lock.

    Nothing is created. No state yet is an empty list. Where the list cannot be
    read, every offer is kept, ``problem`` says why and ``show`` adds no column:
    nothing is known.
    """
    try:
        entries = read_blacklist(local_state_dir(inputs)).entries
    except _UNREADABLE as error:
        return replace(_marked(listing, {}, show=False), problem=line_safe(error))
    return _marked(listing, {e.machine: e.reason for e in entries}, show=show)
