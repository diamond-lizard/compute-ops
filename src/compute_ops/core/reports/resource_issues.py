#!/usr/bin/env python3
# Classify an account inventory against local evidence into report issues.
"""Absence needs complete, verified coverage; presence by ID needs none."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.absence_issues import disappearances
from compute_ops.core.reports.destroy_issues import requests
from compute_ops.core.reports.live_issues import known_facts, present
from compute_ops.core.reports.resource_keys import live_rows

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_results import AccountInventory
    from compute_ops.core.reports.issues import Issue


def resource_issues(inventory: AccountInventory, prefix: str) -> tuple[Issue, ...]:
    """Classify one account inventory; a listing never has to be complete to help.

    Late arrivals take precedence over unrecorded ones for the same row, and a
    record alone never hides a release. Absence is inferred only from complete,
    verified listings of a bound provider.
    """
    live = live_rows(inventory)
    known = known_facts(inventory, prefix)
    asked = requests(inventory.evidence)
    return (*disappearances(inventory, live, asked), *present(known, live, asked))
