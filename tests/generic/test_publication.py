#!/usr/bin/env python3
# Check first-use publication and trusted binding before any remote mutation.
"""First use requires positive authority, proven storage and continuous W."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from publication_support import storage
from state_support import ACCOUNT, SECOND

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status, inspect_layout
from compute_ops.core.state.layout_entries import GUARD, RECEIPT, WRITER
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.publication import ensure_bound, finish_publication
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount


def test_first_binding_and_same_account_rotation(tmp_path: Path) -> None:
    root = tmp_path / "state"
    media = storage(tmp_path)

    def verified() -> VerifiedAccount:
        with installation_guard(root) as guard:
            assert inspect_layout(guard).status is Status.ABSENT
        with pytest.raises(WriterBusyError), writer(root):
            pytest.fail("writer released during verification")
        return ACCOUNT

    with writer(root, create=True) as owner:
        first = ensure_bound(owner, media, verified)
        assert first.revision == 1
        assert inspect_installation(root).observed == first
        bindings = local_evidence(root).bindings
        assert bindings == ((ACCOUNT.provider, ACCOUNT.account_id),)
        rotated = replace(ACCOUNT, verified_at=ACCOUNT.verified_at + 1)
        assert ensure_bound(owner, media, lambda: rotated) == first
        assert finish_publication(owner, media) == first
        other = replace(ACCOUNT, account_id="different")
        with pytest.raises(StateError, match="binding mismatch"):
            ensure_bound(owner, media, lambda: other)
    assert (root / RECEIPT).read_bytes() == Stable(first.installation_id).encode()
    assert {p.name for p in root.iterdir()} == {WRITER, GUARD, RECEIPT, "active"}
    assert inspect_installation(root).observed == first


@pytest.mark.parametrize(
    ("proof", "reason"),
    [
        (None, "could not be shown to belong to a personal account"),
        (SECOND, "First use requires verified Vast inventory ownership"),
    ],
)
def test_no_stage_without_owner_verification(
    tmp_path: Path, proof: VerifiedAccount | None, reason: str
) -> None:
    root = tmp_path / "state"
    with writer(root, create=True) as owner, pytest.raises(StateError, match=reason):
        ensure_bound(owner, storage(tmp_path), lambda: proof)
    assert {p.name for p in root.iterdir()} == {WRITER, GUARD}


def test_unqualified_storage_and_lost_active_refuse_creation(tmp_path: Path) -> None:
    root = tmp_path / "state"
    media = storage(tmp_path)
    with writer(root, create=True) as owner:
        with pytest.raises(StateError, match="No qualified"):
            ensure_bound(owner, replace(media, anchors=()), lambda: ACCOUNT)
        assert not (root / RECEIPT).exists()
        first = ensure_bound(owner, media, lambda: ACCOUNT)
        (root / "active").rename(root / "lost")
        with pytest.raises(StateError, match="lost"):
            ensure_bound(owner, media, lambda: pytest.fail("unexpected account access"))
    assert inspect_installation(root).layout.receipt == Stable(first.installation_id)
    assert not (root / "active").exists()


def test_redirected_active_is_refused_as_state(tmp_path: Path) -> None:
    root = tmp_path / "state"
    media = storage(tmp_path)
    with writer(root, create=True) as owner:
        ensure_bound(owner, media, lambda: ACCOUNT)
        active = root / "active"
        active.symlink_to(active.rename(tmp_path / "moved"), target_is_directory=True)
        with pytest.raises(StateError, match="Cannot inspect"):
            ensure_bound(owner, media, lambda: pytest.fail("unexpected account access"))
        with pytest.raises(StateError, match="Cannot inspect"):
            finish_publication(owner, media)
    assert active.is_symlink()
