#!/usr/bin/env python3
# Bind internal state workflows to the interpreter runtime check.
"""Require a supported Python-linked SQLite release independently of WAL setup."""

import sqlite3
import sys
from collections.abc import Callable
from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from typing import Concatenate

type Check = Callable[[], None]


def eligible(version: tuple[int, ...]) -> bool:
    """Recognise WAL-reset fixes within their own maintenance branches."""
    # The 3.52 release was withdrawn. Do not assume major-version compatibility.
    return (
        (3, 44, 6) <= version < (3, 45)
        or (3, 50, 7) <= version < (3, 51)
        or (3, 51, 3) <= version < (3, 52)
        or (3, 53, 0) <= version < (4,)
    )


def require_runtime(platform: str = sys.platform) -> None:
    """Reject unsupported platforms, engines and bindings before managed state."""
    if platform != "linux":
        message = (
            f"Managed state supports only Linux in this release; {platform} "
            "is not supported"
        )
        raise StateError(message)
    if not eligible(sqlite3.sqlite_version_info):
        message = (
            f"Unsupported SQLite {sqlite3.sqlite_version} linked to Python; "
            "use a WAL-reset corrected release: 3.44.6+ within 3.44, "
            "3.50.7+ within 3.50, 3.51.3+ within 3.51 or 3.53+ within 3.x"
        )
        raise StateError(message)
    require_reader_api(
        getattr(sqlite3, "SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE", None), sqlite3.Connection
    )


def require_reader_api(option: int | None, connection: type[object]) -> None:
    """Reject missing Python bindings before a reader can affect the WAL."""
    if (
        option is None
        or not hasattr(connection, "setconfig")
        or not hasattr(connection, "getconfig")
    ):
        message = (
            f"SQLite {sqlite3.sqlite_version}: use a Python SQLite build "
            "supporting checkpoint-on-close configuration"
        )
        raise StateError(message)


def bind_runtime[**P, T](scope: Callable[Concatenate[Check, P], T]) -> Callable[P, T]:
    """Fix the interpreter check without exposing a caller-supplied policy."""

    def bound(*args: P.args, **kwargs: P.kwargs) -> T:
        """Construct the real scope, leaving validation at context entry."""
        return scope(require_runtime, *args, **kwargs)

    return bound
