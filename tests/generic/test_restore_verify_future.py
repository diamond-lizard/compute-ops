#!/usr/bin/env python3
# A newer backup format may change the layout; it must still be named, not mislabelled.
"""Compatibility is judged from the manifest before any directory layout is enforced."""

import json
import shutil
from typing import TYPE_CHECKING

import pytest
from restore_verify_support import MANIFEST, Fixture, make, refuse

from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.restore_verify_errors import IncompatibleBackupError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _future(fx: Fixture) -> None:
    document = json.loads((fx.backup / MANIFEST).read_bytes())
    (fx.backup / MANIFEST).write_text(json.dumps({**document, "format_version": 2}))


def _extra(fx: Fixture) -> None:
    (fx.backup / "journal.bin").write_bytes(b"x")


def _no_hosts(fx: Fixture) -> None:
    shutil.rmtree(fx.backup / "known-hosts")


def _no_database(fx: Fixture) -> None:
    (fx.backup / NAME).unlink()


@pytest.mark.parametrize("layout", [_extra, _no_hosts, _no_database])
def test_newer_format_with_another_layout_is_incompatible_not_malformed(
    tmp_path: Path, layout: Callable[[Fixture], None]
) -> None:
    fx = make(tmp_path)
    _future(fx)
    layout(fx)
    error = refuse(fx, IncompatibleBackupError, "Unsupported backup format version")
    assert isinstance(error, IncompatibleBackupError)
    assert (error.detected, error.supported) == (2, 1)


@pytest.mark.parametrize(
    ("layout", "message"),
    [
        (_extra, "holds more entries than it declares"),
        (_no_hosts, "exactly its three declared entries"),
        (_no_database, "exactly its three declared entries"),
    ],
)
def test_current_format_with_another_layout_is_still_a_layout_error(
    tmp_path: Path, layout: Callable[[Fixture], None], message: str
) -> None:
    fx = make(tmp_path)
    layout(fx)
    error = refuse(fx, StateError, message)
    assert not isinstance(error, IncompatibleBackupError)
