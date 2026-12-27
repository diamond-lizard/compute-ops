#!/usr/bin/env python3
# Imported by forgetting: the three records which name one instance.
"""The instance record, its host-key entry and its rental attempt, as saved."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3

_RECORDS: Final = (
    "SELECT r.provider, r.native_id, r.label, r.attempt_id, r.slot, "
    "p.provider, p.instance_id, p.state, a.provider, a.result_id, a.label, "
    "a.status = 'confirmed' AND a.gone_at IS NULL AND NOT EXISTS "
    "(SELECT 1 FROM instance_sighting s WHERE s.attempt_id = a.attempt_id) "
    "FROM resource r LEFT JOIN pin_slot p ON p.slot = r.slot "
    "LEFT JOIN attempt a ON a.attempt_id = r.attempt_id "
    "WHERE r.kind = 'instance' "
)
_ORDER: Final = "ORDER BY r.provider, r.native_id"
_ALL: Final = _RECORDS + _ORDER
_ROWS: Final = (
    _RECORDS + "AND (r.provider = ?1 OR p.provider = ?1 OR a.provider = ?1) "
    "AND (r.native_id = ?2 OR p.instance_id = ?2 OR a.result_id = ?2) " + _ORDER
)
_LOOSE: Final = (
    "SELECT slot, instance_id, state FROM pin_slot p WHERE provider = ? "
    "AND state <> 'retired' "
    "AND NOT EXISTS (SELECT 1 FROM resource r WHERE r.slot = p.slot) ORDER BY slot"
)


@dataclass(frozen=True, slots=True)
class Key:
    """One host-key entry which is not retired yet."""

    slot: int
    instance_id: str
    state: str


@dataclass(frozen=True, slots=True)
class Row:
    """One instance record with what its host-key entry and attempt say.

    ``unshown`` is True where its attempt says no provider read has shown it.
    """

    provider: str
    native_id: str
    label: str
    attempt_id: str | None
    slot: int
    key_provider: str | None
    key_id: str | None
    key_state: str | None
    made_by: str | None
    made_id: str | None
    made_label: str | None
    unshown: bool

    @property
    def claims(self) -> frozenset[str]:
        """Return the IDs the record or its attempt names it by."""
        return frozenset(i for i in (self.native_id, self.made_id) if i is not None)

    @property
    def ids(self) -> frozenset[str]:
        """Return every ID any of the three records names."""
        return self.claims | ({self.key_id} if self.key_id is not None else set())

    @property
    def consistent(self) -> bool:
        """Say whether the three records name the same provider and ID."""
        own = (self.provider, self.native_id)
        made = (self.made_by, self.made_id)
        return (self.key_provider, self.key_id) == own and (
            self.attempt_id is None or made == own
        )


def _read(db: sqlite3.Connection, sql: str, *values: str) -> tuple[Row, ...]:
    rows = db.execute(sql, values)
    return tuple(Row(*(*row[:-1], bool(row[-1]))) for row in rows)


def rows_naming(db: sqlite3.Connection, provider: str, native: str) -> tuple[Row, ...]:
    """Read every instance record which names this ID in any of its records."""
    return _read(db, _ROWS, provider, native)


def all_rows(db: sqlite3.Connection) -> tuple[Row, ...]:
    """Read every instance record, of every provider."""
    return _read(db, _ALL)


def loose_keys(db: sqlite3.Connection, provider: str) -> tuple[Key, ...]:
    """Read the host-key entries which no instance record holds."""
    return tuple(Key(*row) for row in db.execute(_LOOSE, (provider,)))
