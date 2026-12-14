#!/usr/bin/env python3
# Guard managed state scopes before starting their generators.
"""Require a supported Python-linked SQLite release independently of WAL setup."""

import sqlite3
from contextlib import contextmanager
from functools import wraps
from typing import TYPE_CHECKING

from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from contextlib import AbstractContextManager


def eligible(version: tuple[int, ...]) -> bool:
    """Recognise WAL-reset fixes within their own maintenance branches."""
    # The 3.52 release was withdrawn. Do not assume major-version compatibility.
    return (
        (3, 44, 6) <= version < (3, 45)
        or (3, 50, 7) <= version < (3, 51)
        or (3, 51, 3) <= version < (3, 52)
        or (3, 53, 0) <= version < (4,)
    )


def require_runtime() -> None:
    """Reject unsupported engines and bindings before touching managed state."""
    if not eligible(sqlite3.sqlite_version_info):
        message = (
            f"Unsupported SQLite {sqlite3.sqlite_version} linked to Python; "
            "use a WAL-reset corrected release: 3.44.6+ within 3.44, "
            "3.50.7+ within 3.50, 3.51.3+ within 3.51 or 3.53+ within 3.x"
        )
        raise StateError(message)
    if not (
        hasattr(sqlite3, "SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE")
        and hasattr(sqlite3.Connection, "setconfig")
        and hasattr(sqlite3.Connection, "getconfig")
    ):
        message = (
            f"SQLite {sqlite3.sqlite_version}: use a Python SQLite build "
            "supporting checkpoint-on-close configuration"
        )
        raise StateError(message)


def admission[**P, T](
    check: Callable[[], None], scope: Callable[P, Iterator[T]]
) -> Callable[P, AbstractContextManager[T]]:
    """Check admission on entry, before any effect of the supplied scope."""

    @contextmanager
    @wraps(scope)
    def enter(*args: P.args, **kwargs: P.kwargs) -> Iterator[T]:
        check()
        yield from scope(*args, **kwargs)

    return enter


def managed[**P, T](
    scope: Callable[P, Iterator[T]],
) -> Callable[P, AbstractContextManager[T]]:
    """Bind managed context managers to the actual interpreter runtime."""
    return admission(require_runtime, scope)
