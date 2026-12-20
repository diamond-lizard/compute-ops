#!/usr/bin/env python3
# Kill a real child before receipt replacement or during abandonment with make pytest.
"""A permanent hold keeps every receipt, tree and temporary file for inspection."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_hold_support import abandon, publish, tree
from publication_process import kill_child
from publication_support import storage

from compute_ops.core.state.layout_entries import RECEIPT, STAGE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import (
    Phase,
    Stable,
    Switch,
    parse_receipt,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _pending(root: Path, phase: Phase) -> Switch:
    receipt = parse_receipt((root / RECEIPT).read_bytes())
    assert isinstance(receipt, Switch)
    assert receipt.phase is phase
    return receipt


def _held(root: Path, match: str) -> None:
    before = tree(root)
    for _ in range(2):
        with writer(root) as owner, pytest.raises(StateError, match=match):
            finish_publication(owner, storage(root.parent))
        assert tree(root) == before


@pytest.mark.parametrize("prior", [False, True])
@pytest.mark.parametrize(
    ("phase", "pending"),
    [("replacing-switched", Phase.PREPARED), ("replacing-stable", Phase.SWITCHED)],
)
def test_killed_receipt_replacement_is_held(
    tmp_path: Path, phase: str, pending: Phase, *, prior: bool
) -> None:
    root = tmp_path / "state"
    kill_child(publish, root, phase, install(root) if prior else None)
    receipt = _pending(root, pending)
    (temporary,) = root.glob("publication-tmp-*")
    switched = replace(receipt, phase=Phase.SWITCHED)
    written = switched if pending is Phase.PREPARED else Stable(receipt.incoming)
    assert parse_receipt(temporary.read_bytes()) == written
    assert (root / "active").is_dir()
    retained = list(root.glob(f"{STAGE}*"))
    assert bool(retained) is (prior and pending is Phase.PREPARED)
    _held(root, "Interrupted publication receipt")


@pytest.mark.parametrize("kind", ["never", "lost"])
def test_interrupted_abandonment_is_held(tmp_path: Path, kind: str) -> None:
    root = tmp_path / "state"
    kill_child(abandon, root, "removing", kind)
    receipt = _pending(root, Phase.PREPARED)
    assert receipt.outgoing is None
    assert (receipt.prior is None) is (kind == "never")
    assert not (root / "active").exists()
    (remaining,) = root.glob(f"{STAGE}*")
    assert remaining.name == STAGE + receipt.token
    _held(root, "Publication uncertain")
