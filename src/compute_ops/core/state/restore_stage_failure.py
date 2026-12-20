#!/usr/bin/env python3
# Report a failed staging while the exclusive guard still authorises cleanup.
"""Storage and SQLite failures become state errors; cleanup notes are attached."""

import sqlite3
from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.restore_stage_residue import Reserved, release
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.publication_io import Publication

_FAILED = "Cannot stage the restore safely; check access and space"


def converted(error: BaseException) -> BaseException:
    """Report storage and SQLite failures as state errors; keep everything else."""
    if isinstance(error, OSError | sqlite3.Error):
        replacement = StateError(_FAILED)
        replacement.__cause__ = error
        return replacement
    return error


@contextmanager
def cleaning(job: Publication) -> Iterator[Reserved]:
    """On failure remove or name what was reserved, then raise the failure."""
    held = Reserved()
    try:
        yield held
    except BaseException as error:
        failure = converted(error)
        release(job, held, failure)
        if failure is error:
            raise
        raise failure from error
