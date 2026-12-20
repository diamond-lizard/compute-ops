#!/usr/bin/env python3
# Check reserved root names, lost coordination and private file safety with make pytest.
"""Never read legacy contents or repair a foreign directory to allow reuse."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from installation_support import install

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import GUARD, MARKER, RECEIPT, WRITER
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "name",
    [
        "instances.json",
        "volumes.json",
        "host-keys.json",
        "attempts.json",
        "known-hosts",
        "development/instances.json",
        "production/known-hosts",
    ],
)
def test_legacy_state_never_establishes_a_new_writer(tmp_path: Path, name: str) -> None:
    old = tmp_path / name
    old.parent.mkdir(exist_ok=True)
    old.write_bytes(b"not JSON")
    with pytest.raises(StateError, match="Legacy"):
        inspect_installation(tmp_path)
    with pytest.raises(StateError, match="Legacy"), writer(tmp_path, create=True):
        pytest.fail("unexpected creation")
    assert not (tmp_path / WRITER).exists()
    assert old.read_bytes() == b"not JSON"


@pytest.mark.parametrize("missing", [GUARD, WRITER])
def test_lost_locks_are_not_replaced(tmp_path: Path, missing: str) -> None:
    install(tmp_path)
    (tmp_path / "active").rename(tmp_path / "preserved")
    (tmp_path / missing).unlink()
    with pytest.raises(StateError, match=r"Missing|guard"):
        inspect_installation(tmp_path)
    with (
        pytest.raises(StateError, match=r"Missing|guard"),
        writer(tmp_path, create=True),
    ):
        pytest.fail("lost lock replaced")
    assert not (tmp_path / missing).exists()


@pytest.mark.parametrize("name", [RECEIPT, f"active/{MARKER}"])
@pytest.mark.parametrize(
    "damage", ["missing", "symlink", "partial", "oversize", "public"]
)
def test_untrusted_metadata_refused(tmp_path: Path, name: str, damage: str) -> None:
    install(tmp_path)
    path = tmp_path / name
    original = path.read_bytes()
    if damage == "symlink":
        path.rename(tmp_path / "outside")
        path.symlink_to(tmp_path / "outside")
    elif damage == "missing":
        path.unlink()
    elif damage == "public":
        path.chmod(0o640)
    else:
        value = original[:-1] if damage == "partial" else original + b"x" * 300
        path.write_bytes(value)
    with pytest.raises(StateError, match=r"receipt|Unrecognised"):
        inspect_installation(tmp_path)
    if damage == "symlink":
        assert path.is_symlink()
    if damage == "missing":
        assert not path.exists()


def test_temporary_receipt_blocks_only_creation(tmp_path: Path) -> None:
    backup = tmp_path / "backups"
    backup.mkdir()
    note = tmp_path / "notes.json"
    note.write_bytes(b"keep")
    assert inspect_installation(tmp_path).layout.status is Status.ABSENT
    temporary = tmp_path / f"publication-tmp-{uuid4().hex}"
    temporary.touch()
    with pytest.raises(StateError, match="Interrupted"), writer(tmp_path, create=True):
        pytest.fail("interrupted receipt was ignored")
    assert set(tmp_path.iterdir()) == {temporary, backup, note}
    assert note.read_bytes() == b"keep"
