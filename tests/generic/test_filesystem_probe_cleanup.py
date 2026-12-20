#!/usr/bin/env python3
# Exercise filesystem probe cleanup after a replacement.
"""A capability probe must leave unrelated replacements untouched."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.filesystem_probe import probe_filesystem
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.native_rename import Move


def test_probe_cleanup_cannot_delete_an_unrelated_replacement(tmp_path: Path) -> None:
    fs = native_filesystem()
    install(tmp_path)

    def substitute(parent: int, source: str, dest: str, mode: Move) -> None:
        fs.rename(parent, source, dest, mode)
        (tmp_path / dest).rename(tmp_path / "saved")
        (tmp_path / dest).mkdir(mode=0o700)

    with (
        writer(tmp_path) as owner,
        installation_guard(tmp_path, exclusive=owner) as guard,
        pytest.raises(StateError, match="Cannot identify probe directory"),
    ):
        probe_filesystem(guard, replace(fs, rename=substitute))
    assert (tmp_path / "saved" / "proof").read_bytes() == b"first"
    (untouched,) = tmp_path.glob(".publication-check-*")
    assert not list(untouched.iterdir())
