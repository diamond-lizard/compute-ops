#!/usr/bin/env python3
# Exercise path dependencies over real interrupted exchanges with make check-persistent.
"""Do not remove a tree needed to reach a protected sibling backup."""

from dataclasses import replace
from pathlib import Path

import pytest
from installation_support import install
from publication_barrier_support import ReceiptBarrier
from switch_support import pause_after_switch

from compute_ops.core.state.layout_entries import RECEIPT, STAGE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase
from compute_ops.core.state.schema import StateError


def _route(old: Path, spelling: str) -> Path:
    root = old.parent
    if spelling == "direct":
        return old / ".." / "backups"
    link = root.parent / "external"
    if spelling == "absolute":
        link.symlink_to(old / ".." / "backups")
        return link
    if spelling == "suffix":
        link.symlink_to(old)
        return link / ".." / "backups"
    nested = root.parent / "nested"
    nested.symlink_to(Path(root.name) / old.name / "known-hosts" / ".." / "..")
    link.symlink_to(nested.name)
    return link / "backups"


def _inventory(old: Path) -> dict[Path, tuple[int, int, int]]:
    result = {}
    for path in (old, *old.rglob("*")):
        info = path.lstat()
        result[path] = (info.st_ino, info.st_size, info.st_mtime_ns)
    return result


@pytest.mark.parametrize("phase", list(Phase))
@pytest.mark.parametrize("spelling", ["direct", "absolute", "suffix", "nested"])
def test_route_survives_refusal(tmp_path: Path, phase: Phase, spelling: str) -> None:
    root = tmp_path / "state"
    first = install(root)
    backup = root / "backups"
    backup.mkdir()
    (backup / "data").write_bytes(b"protected")
    effects = ReceiptBarrier(root, blocked=False)
    plan = pause_after_switch(root, first, effects.storage(), phase=phase)
    old = root / (STAGE + plan.token)
    source = _route(old, spelling)
    original = _inventory(old)
    active = (root / "active").stat().st_ino
    assert source.samefile(backup)
    unsafe = replace(effects.storage(), protected=(source,))
    with writer(root) as owner, pytest.raises(StateError, match="Protected input"):
        finish_publication(owner, unsafe)
    assert _inventory(old) == original
    assert (root / RECEIPT).read_bytes() == plan.encode()
    assert not list(root.glob("publication-tmp-*"))
    assert (source / "data").read_bytes() == b"protected"
    safe = root.parent / "safe"
    safe.symlink_to(Path(root.name) / "backups")
    media = replace(effects.storage(), protected=(safe,))
    with writer(root) as owner:
        result = finish_publication(owner, media)
    assert result is not None
    assert result.installation_id == plan.incoming
    assert (root / "active").stat().st_ino == active
    assert effects.moves == [Move.EXCHANGE]
    assert not old.exists()
    assert (safe / "data").read_bytes() == b"protected"
