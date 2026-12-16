#!/usr/bin/env python3
# Ask the account once by exact label after a create that did not plainly succeed.
"""A single recheck either adopts one exact match or leaves the attempt unclear."""

from typing import TYPE_CHECKING

from vast_engine.label_visibility import LabelNotVisibleError
from vast_engine.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

    from vast_engine.rental_run import RentalRun


def recheck(run: RentalRun, lookup: Callable[[], str | None]) -> str | None:
    """Return the one exactly labelled resource's ID, or hold the attempt unclear.

    A failed lookup proves nothing either way, so it is treated like finding no
    exact match: the possible charge is retained and the caller reports why.
    """
    try:
        found = lookup()
    except VastApiError, LabelNotVisibleError:
        found = None
    if found is None:
        run.unclear()
    return found
