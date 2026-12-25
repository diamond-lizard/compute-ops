#!/usr/bin/env python3
# Imported by the damaged identity CLI tests: make records and slots disagree.
"""Each damage is one saved column of a real record; nothing else is touched."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged, value
from destroy_records import instance
from destroy_support import site
from resource_fixtures import adopted

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

MISFIT = "do not fit together"
RENAMED = "UPDATE resource SET native_id = '8'"
MOVED = "UPDATE resource SET provider = 'other'"


def said_of(native: str) -> str:
    """Return the refusal which names one instance with a damaged record."""
    return f"The saved record of instance vast:{native} and its host key record"


def label_of(place: Site) -> str:
    """Return the label of the only rental attempt for an instance."""
    sql = "SELECT label FROM attempt WHERE kind = 'instance'"
    return value(place.access.root, sql)


def swap_slots(root: Path, first: str, second: str) -> None:
    """Give each of two records the other's host-key slot."""
    query = "SELECT slot FROM resource WHERE native_id = "
    one = value(root, f"{query}'{first}'")
    two = value(root, f"{query}'{second}'")
    for slot, native in (("99", first), (one, second), (two, first)):
        sql = f"UPDATE resource SET slot = {slot} WHERE native_id = '{native}'"  # noqa: S608
        damaged(root, sql)


def swapped(folder: Path) -> Site:
    """Record instances 9 and 12, each holding the other's slot."""
    place = site(folder / "s")
    instance(place)
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    swap_slots(place.access.root, "9", "12")
    return place
