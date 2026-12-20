#!/usr/bin/env python3
# Drain live statements before leaving a guarded SQLite connection scope.
"""A partially consumed statement must not defer physical close past the locks."""

import sqlite3
from collections.abc import Callable, Iterable, Mapping
from typing import Protocol, overload, override
from weakref import WeakSet

from compute_ops.core.state.schema import StateError


class _Positional(Protocol):
    def __len__(self) -> int: ...

    def __getitem__(self, key: int, /) -> object: ...


type _Values = _Positional | Mapping[str, object]


class StateConnection(sqlite3.Connection):
    """Keep only still-referenced cursors; SQLite owns its normal statement cache."""

    installation_id: str | None = None
    _pending: WeakSet[sqlite3.Cursor] | None = None

    @overload
    def cursor(self, factory: None = None) -> sqlite3.Cursor: ...

    @overload
    def cursor[C: sqlite3.Cursor](
        self,
        factory: Callable[[sqlite3.Connection], C],
    ) -> C: ...

    @override
    def cursor(
        self, factory: Callable[[sqlite3.Connection], sqlite3.Cursor] | None = None
    ) -> sqlite3.Cursor:
        """Track explicit cursors as well as connection shortcuts until close."""
        cursor = super().cursor() if factory is None else super().cursor(factory)
        if self._pending is None:
            self._pending = WeakSet()
        self._pending.add(cursor)
        return cursor

    @override
    def execute(self, sql: str, parameters: _Values = (), /) -> sqlite3.Cursor:
        """Use the same scoped cursor path for a single statement."""
        return self.cursor().execute(sql, parameters)

    @override
    def executemany(self, sql: str, parameters: Iterable[_Values], /) -> sqlite3.Cursor:
        """Keep batch statements within this connection's lifetime."""
        return self.cursor().executemany(sql, parameters)

    @override
    def executescript(self, sql_script: str, /) -> sqlite3.Cursor:
        """Track the cursor for a sequence of statements."""
        return self.cursor().executescript(sql_script)

    @override
    def blobopen(
        self,
        table: str,
        column: str,
        row: int,
        /,
        *,
        readonly: bool = False,
        name: str = "main",
    ) -> sqlite3.Blob:
        """Refuse incremental handles whose lifetime could escape the state scope."""
        message = "Incremental blob handles are not supported in state transactions"
        raise StateError(message)

    @override
    def close(self) -> None:
        """Finalize statements before SQLite's close-time checkpoint."""
        try:
            self._drain()
        finally:
            super().close()

    def _drain(self) -> None:
        pending, self._pending = self._pending, None
        for cursor in pending or ():
            cursor.close()
