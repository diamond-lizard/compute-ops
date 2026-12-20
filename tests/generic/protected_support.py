#!/usr/bin/env python3
# Model an external spelling of a real object for protected input tests.
"""Vary only input metadata, preserving native publication and disposal."""

from dataclasses import replace
from typing import TYPE_CHECKING

from publication_support import storage

if TYPE_CHECKING:
    import os
    from pathlib import Path

    from compute_ops.core.state.publication_context import Storage


def alternate(anchor: Path, target: Path, *, nested: bool = False) -> Storage:
    """Project one real identity at a different path without mounting anything."""
    alias = anchor.resolve(strict=True) / "external"
    alias.mkdir()
    source = alias / "snapshot" if nested else alias
    if nested:
        source.touch()

    def inspect(path: Path) -> os.stat_result:
        return target.stat() if path == alias else path.stat()

    return replace(storage(anchor), protected=(source,), input_stat=inspect)
