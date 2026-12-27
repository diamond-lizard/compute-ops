#!/usr/bin/env python3
# Imported by the tests of state directories reached through links.
"""Make directory links and point them elsewhere."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def linked(at: Path, target: Path) -> Path:
    """Create the link ``at`` leading to ``target`` and return it."""
    at.symlink_to(target, target_is_directory=True)
    return at


def two_places(folder: Path) -> tuple[Path, Path, Path]:
    """Return two private directories and a link to the first, all in ``folder``."""
    first, second = folder / "first", folder / "second"
    first.mkdir(mode=0o700)
    second.mkdir(mode=0o700)
    return first, second, linked(folder / "state", first)


def retargeting(at: Path, target: Path) -> Callable[[], None]:
    """Return an action which points the link ``at`` to ``target``."""

    def move() -> None:
        at.unlink()
        linked(at, target)

    return move
