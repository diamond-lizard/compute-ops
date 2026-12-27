#!/usr/bin/env python3
# Imported by rentals and reports: every set of records which contradict each other.
"""Each set is named by an ID forced forgetting selects in it; none is judged."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.contradiction_sets import (
    contradicting_sets,
    unheld_attempts,
)
from compute_ops.core.state.instance_choice import AmbiguousRecordsError
from compute_ops.core.state.instance_found import Records
from compute_ops.core.state.instance_readable import forcible
from compute_ops.core.state.instance_records import Row
from compute_ops.core.state.instance_selection import select_records
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.contradiction_sets import Attempted, Member


@dataclass(frozen=True, slots=True)
class Contradiction:
    """One connected set of records which contradict each other.

    ``records`` names the set by ID: ``target`` is one instance record,
    ``others`` the rest, and ``keys`` only the host-key entries which no record
    holds. ``forcible`` says that forced forgetting works with that ID, and
    ``attempts`` what rental attempts which no record holds say of these IDs.
    """

    records: Records
    forcible: bool
    attempts: tuple[Attempted, ...] = ()

    @property
    def ref(self) -> ResourceId:
        """Return the ID the set is named by."""
        return ResourceId(self.records.provider, self.records.named)

    @property
    def label(self) -> str | None:
        """Return the set's label, if its records carry exactly one."""
        target = self.records.target
        rows = (*self.records.others, *([] if target is None else [target]))
        found = {x for r in rows for x in (r.label, r.made_label) if x is not None}
        found |= {attempt.label for attempt in self.attempts}
        return found.pop() if len(found) == 1 else None


def _named(db: sqlite3.Connection, part: set[Member]) -> Contradiction:
    """Name a set by the first ID which forced forgetting can work with."""
    rows = [m for m in part if isinstance(m, Row)]
    keys = [m for m in part if not isinstance(m, Row)]
    # A record which contradicts itself comes first: a healthy one is never named.
    rows.sort(key=lambda row: (row.consistent, row.provider, row.native_id))
    keys.sort(key=lambda held: (held[0], held[1].instance_id))
    # The records' own IDs come first.
    ids = [(row.provider, row.native_id) for row in rows]
    for row in rows:
        made, key = (row.made_by, row.made_id), (row.key_provider, row.key_id)
        ids += [(p, i) for p, i in (made, key) if p is not None and i is not None]
    ids += [(provider, key.instance_id) for provider, key in keys]
    loose, attempts = tuple(key for _, key in keys), unheld_attempts(db, keys)
    # Forced forgetting verifies the account, so only a bound provider will do.
    usable = [pair for pair in ids if account_id(db, pair[0]) is not None]
    for provider, native in dict.fromkeys(usable):
        try:
            found = select_records(db, ResourceId(provider, native))
        except AmbiguousRecordsError:
            continue
        target = found.target
        if target is None:
            ours = not set(found.keys).isdisjoint(loose)
        else:
            # A healthy record is not named beside one which is not.
            healthy = target.consistent and not rows[0].consistent
            ours = target in rows and not healthy
        if ours and forcible(db, found):
            rest = tuple(row for row in rows if row != target)
            records = Records(provider, native, target, rest, loose)
            return Contradiction(records, forcible=True, attempts=attempts)
    provider, native = (usable or ids)[0]
    first = rows[0] if rows else None
    records = Records(provider, native, first, tuple(rows[1:]), loose)
    return Contradiction(records, forcible=False, attempts=attempts)


def contradictory_records(db: sqlite3.Connection) -> tuple[Contradiction, ...]:
    """Read every connected set of contradicting records, from one snapshot."""
    found = [_named(db, part) for part in contradicting_sets(db)]
    return tuple(sorted(found, key=lambda c: (c.ref.provider, c.ref.native_id)))
