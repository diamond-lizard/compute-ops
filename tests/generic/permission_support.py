#!/usr/bin/env python3
# Withdraw permission on a disposable directory for unprivileged regression tests.
"""Restore the original mode afterwards, even when the operation under test fails."""

import os
import stat
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextmanager
def inaccessible(directory: Path) -> Iterator[None]:
    """Fail loudly if the effective user could still read, e.g. when root."""
    original = stat.S_IMODE(directory.stat().st_mode)
    directory.chmod(0)
    try:
        assert not os.access(directory, os.R_OK, effective_ids=True), "Run unprivileged"
        yield
    finally:
        directory.chmod(original)
