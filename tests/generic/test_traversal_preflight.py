#!/usr/bin/env python3
# Check pre-switch, abandonment and receipt admission with make check-persistent.
"""Protect the complete route before either a destructive or preparatory effect."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from absent_stage_support import prepare_root
from installation_support import install
from publication_support import publish_copy, storage

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import MARKER, RECEIPT, STAGE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Stable, marker
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_refuse_before_switch_then_allow_unrelated_parent_step(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    backup = root / "backups"
    backup.mkdir()
    source = root / "active" / ".." / "backups"
    media = replace(storage(tmp_path), protected=(source,))
    with pytest.raises(StateError, match="Protected input"):
        publish_copy(root, first, media)
    assert inspect_installation(root).observed == first
    assert not list(root.glob(f"{STAGE}*"))
    assert not list(root.glob("publication-tmp-*"))
    assert source.samefile(backup)
    sibling = tmp_path / "ordinary"
    sibling.mkdir()
    safe = sibling / ".." / root.name / backup.name
    result = publish_copy(root, first, replace(media, protected=(safe,)))
    assert result.installation_id != first.installation_id
    assert safe.samefile(backup)


def test_protected_traversal_prevents_stage_abandonment(tmp_path: Path) -> None:
    root = tmp_path / "state"
    prepare_root(root, lost=False)
    (stage,) = root.glob(f"{STAGE}*")
    backup = root / "backups"
    backup.mkdir()
    original = (root / RECEIPT).read_bytes()
    source = stage / "operations" / ".." / ".." / backup.name
    media = replace(storage(tmp_path), protected=(source,))
    with writer(root) as owner, pytest.raises(StateError, match="Protected input"):
        finish_publication(owner, media)
    assert source.samefile(backup)
    assert (stage / MARKER).is_file()
    assert (root / RECEIPT).read_bytes() == original
    assert not list(root.glob("publication-tmp-*"))
    safe = replace(media, protected=(backup,))
    with writer(root) as owner:
        assert finish_publication(owner, safe) is None
    assert not stage.exists()
    assert backup.is_dir()


@pytest.mark.parametrize("existing", [True, False])
def test_stale_input_before_receipt(tmp_path: Path, *, existing: bool) -> None:
    root = tmp_path / "state"
    first = install(root) if existing else None
    receipt = Stable(first.installation_id) if first else None
    source = tmp_path / "backup"
    source.mkdir()
    media = replace(storage(tmp_path), protected=(source,))
    with (
        writer(root, create=True, inputs=media) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        job = media.checked(guard)
        source.rename(tmp_path / "moved")
        with pytest.raises(StateError, match="verify protected input"):
            job.persist(receipt, Stable("123456781234412381234567890abcde"))
    assert not list(root.glob("publication-tmp-*"))
    if receipt is None:
        assert not (root / RECEIPT).exists()
    else:
        assert (root / RECEIPT).read_bytes() == receipt.encode()
        assert (root / "active" / MARKER).read_bytes() == marker(receipt.current)
