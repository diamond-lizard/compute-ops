#!/usr/bin/env python3
# Build isolated import-checker inputs for make pytest.
"""Provide small test checkouts without importing the code under inspection."""

from pathlib import Path
from typing import TYPE_CHECKING

from import_graph import check_imports

if TYPE_CHECKING:
    from collections.abc import Iterable


def check_tree(
    root: Path,
    files: dict[str, str],
    *,
    runtime_roots: Iterable[str] = (),
) -> list[str]:
    """Analyze a checkout without adding any of its directories to sys.path."""
    for name, source in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return list(check_imports(root, map(Path, files), runtime_roots))
