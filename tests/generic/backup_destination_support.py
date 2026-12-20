#!/usr/bin/env python3
# Build disposable roots and open backup destinations for path tests.
"""Use real roots and descriptors; faults enter only through Filesystem callables."""

from contextlib import contextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from installation_support import install

from compute_ops.core.state.backup_destination import backup_destination
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.backup_destination import Destination
    from compute_ops.core.state.filesystem import Filesystem

WHEN = datetime(2026, 12, 17, 1, 2, 3, tzinfo=UTC)


def make_root(tmp_path: Path) -> Path:
    """Publish a real installation below the canonical test directory."""
    root = tmp_path.resolve() / "state"
    install(root)
    return root


def outside(tmp_path: Path) -> Path:
    """Create a private sibling directory of the state root."""
    out = tmp_path.resolve() / "out"
    out.mkdir()
    out.chmod(0o700)
    return out


def listing(top: Path) -> list[str]:
    """Name every entry below a tree without following links."""
    return sorted(str(item.relative_to(top)) for item in top.rglob("*"))


@contextmanager
def opened(
    root: Path,
    to: Path | None = None,
    filesystem: Filesystem | None = None,
    suffix: str = "t1",
) -> Iterator[Destination]:
    """Open a destination inside the real writer and installation scopes."""
    fs = native_filesystem() if filesystem is None else filesystem
    with (
        writer(root) as owner,
        installation(root, owner) as tree,
        backup_destination(
            owner, tree, fs, to, clock=lambda: WHEN, token=lambda: suffix
        ) as destination,
    ):
        yield destination


def refused(tmp_path: Path, root: Path, target: Path, match: str) -> None:
    """Require a StateError and an unchanged tree for an explicit destination."""
    before = listing(tmp_path)
    with pytest.raises(StateError, match=match), opened(root, target):
        pass
    assert listing(tmp_path) == before
