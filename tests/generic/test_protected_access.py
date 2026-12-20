#!/usr/bin/env python3
# Exercise effective permissions on disposable inputs with make check-persistent.
"""Refuse inaccessible inputs before creation, switching or predecessor removal."""

import os
import stat
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_support import candidate, storage
from state_support import ACCOUNT

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.publication_receipt import marker
from compute_ops.core.state.publication_switch import commit_stage
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextmanager
def _deny(path: Path, mode: int, denied: int) -> Iterator[None]:
    original = stat.S_IMODE(path.stat().st_mode)
    path.chmod(mode)
    try:
        assert not os.access(path, denied, effective_ids=True), "Run unprivileged"
        yield
    finally:
        path.chmod(original)


@pytest.mark.parametrize(
    ("kind", "mode", "denied"),
    [
        ("file", 0, os.R_OK),
        ("directory", 0o100, os.R_OK),
        ("directory", 0o400, os.X_OK),
        ("ancestor", 0o400, os.X_OK),
    ],
)
def test_preflight(tmp_path: Path, kind: str, mode: int, denied: int) -> None:
    root = tmp_path / "state"
    backup = tmp_path / "backup"
    backup.mkdir()
    source = backup / "data"
    source.write_bytes(b"original")
    protected = backup if kind == "directory" else source
    media = replace(storage(tmp_path), protected=(protected,))
    target = source if kind == "file" else backup
    with (
        _deny(target, mode, denied),
        pytest.raises(StateError, match="verify protected input"),
        writer(root, create=True, inputs=media),
    ):
        pytest.fail("created state")
    assert not root.exists()
    with writer(root, create=True, inputs=media) as owner:
        assert ensure_bound(owner, media, lambda: ACCOUNT).revision == 1
    assert source.read_bytes() == b"original"


def test_revoked_before_switch(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    source = tmp_path / "backup"
    source.touch()
    media = replace(storage(tmp_path), protected=(source,))
    before = (root / RECEIPT).read_bytes()
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        job = media.checked(guard)
        stage, facts = candidate(job, first)
        with _deny(source, 0, os.R_OK), pytest.raises(StateError, match="input access"):
            commit_stage(job, stage, facts)
    assert (root / RECEIPT).read_bytes() == before
    assert (root / "active" / MARKER).read_bytes() == marker(first.installation_id)
