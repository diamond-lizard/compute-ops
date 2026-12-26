#!/usr/bin/env python3
# Imported by volume releases: listed volumes, their names and which have no record.
"""Every reported name is kept, because which one Vast keeps is not known."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.listed_without_record import Unrecorded
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.providers.base.identity import ResourceId

_HEADING: Final = "Listed volumes without a local record:"
_NONE: Final = "No listed volume is without a local record."
_ADVICE: Final = (
    "One of them may be this request's volume, because the name that was sent may "
    "not be returned; others may be your own."
)


@dataclass(frozen=True, slots=True)
class ListedVolume:
    """One listed volume: its ID and every non-empty name reported for it."""

    ref: ResourceId
    names: frozenset[str]


type VolumeListing = Callable[[], tuple[ListedVolume, ...]]
"""Read every volume of the account, or raise ProviderCallError; never a part."""


def _line(row: ListedVolume) -> str:
    names = ", ".join(sorted(map(line_safe, row.names)))
    word = "name" if len(row.names) == 1 else "names"
    return f"  {qualified(row.ref)} ({f'{word} {names}' if names else 'no name'})"


def volumes_without_record(
    db: sqlite3.Connection, provider: str, rows: Iterable[ListedVolume]
) -> Unrecorded:
    """Word each of ``rows`` from ``provider`` which has no current record.

    ``db`` is a snapshot of the state and ``rows`` come from one full listing.
    The text is never empty: it also says when there is no such volume.
    """
    volume = ResourceKind.VOLUME
    found = [
        row
        for row in rows
        if row.ref.provider == provider and recorded(db, row.ref, volume) is None
    ]
    if not found:
        return Unrecorded(text=_NONE)
    text = "\n".join([_HEADING, *map(_line, found), _ADVICE])
    return Unrecorded(frozenset(row.ref for row in found), text)
